"""
Module for loading PPM (P3, P6) and JPEG images.

This module provides high-performance, memory-efficient functions for
parsing and loading PPM files (ASCII P3 and Binary P6) and standard JPEGs.
It includes robust error handling and linear color scaling from any
bit depth (1-16 bit) to a standard 8-bit RGB QImage.

Performance Optimizations:
- P6 (8-bit, max_val=255): Uses f.readinto() for a direct, zero-copy
  read into the QImage memory buffer.
- P3/P6 (scaling needed): Uses a pre-calculated Look-Up Table (LUT)
  to replace expensive floating-point math in the inner loops.
- P3: Uses a low-level, JIT-compiled parser (Numba) to parse ASCII
  numbers at C-like speeds, avoiding Python's string/list overhead.
"""

from typing import List, Tuple

# --- PERFORMANCE IMPORTS ---
import numpy as np
from numba import jit
from PySide6.QtGui import QImage

# ---------------------------


class ImageLoaderError(Exception):
    """Custom exception raised for all image loading and parsing errors."""

    pass


def load_image(path: str) -> QImage:
    """
    Main entry point for loading an image.

    Detects the file type based on the extension and delegates to the
    appropriate loader (JPEG or PPM).
    """
    path_lower = path.lower()
    if path_lower.endswith((".jpg", ".jpeg")):
        # Use QImage's built-in loader for JPEGs
        img = QImage(path)
        if img.isNull():
            raise ImageLoaderError(f"Failed to load JPEG file: {path}")
        return img
    elif path_lower.endswith(".ppm"):
        # Use our custom, high-performance PPM loader
        return _load_ppm(path)
    else:
        raise ImageLoaderError(f"Unsupported file format: {path}")


def _load_ppm(path: str) -> QImage:
    """
    Loads and parses a PPM file (P3 or P6) in a memory-efficient way.

    This function opens the file, parses the header, and then delegates
    to the specialized P3 (ASCII) or P6 (binary) processing functions.
    """
    try:
        with open(path, "rb") as f:
            # Read header
            magic, width, height, max_val, leftover_tokens = _parse_ppm_header(f)

            if max_val <= 0 or max_val > 65535:
                raise ImageLoaderError(f"Invalid maximum color value: {max_val}")

            # Determine data format (1 or 2 bytes per channel)
            bytes_per_channel = 1 if max_val < 256 else 2

            # Load data
            if magic == b"P3":
                # P3: Process streamed ASCII data directly into QImage
                return _process_p3_data_streamed(f, width, height, max_val, leftover_tokens)
            elif magic == b"P6":
                # P6: Process chunked binary data directly into QImage
                return _process_p6_data_chunked(f, width, height, max_val, bytes_per_channel)
            else:
                raise ImageLoaderError(f"Unsupported PPM format: {magic}. Only P3 and P6.")

    except FileNotFoundError:
        raise ImageLoaderError(f"File not found: {path}")
    except Exception as e:
        if isinstance(e, ImageLoaderError):
            raise
        raise ImageLoaderError(f"Error while parsing PPM: {e}")


def _parse_ppm_header(f) -> Tuple[bytes, int, int, int, List[str]]:
    """
    Parses the PPM header (magic, W, H, max_val), ignoring comments.

    It reads line by line, decodes as 'latin-1', strips comments,
    and splits by whitespace. It handles the case where pixel data
    might start on the same line as the max_val definition.
    """
    magic = f.readline().strip()
    if magic not in (b"P3", b"P6"):
        raise ImageLoaderError(f"File is not a valid PPM (bad magic number): {magic}")

    header_parts: List[str] = []
    # Loop until we have at least 3 parts (W, H, max_val)
    while len(header_parts) < 3:
        line_bytes = f.readline()
        if not line_bytes:
            raise ImageLoaderError("Incomplete PPM header.")

        try:
            # Decode as latin-1, which safely maps all 256 byte values
            line_str = line_bytes.decode("latin-1")
        except UnicodeDecodeError:
            raise ImageLoaderError("PPM header encoding error. Expected ASCII/latin-1.")

        # Remove comments
        comment_start = line_str.find("#")
        if comment_start != -1:
            line_str = line_str[:comment_start]

        # Split the string (handles all whitespace types) and add to our parts
        header_parts.extend(line_str.split())

    try:
        width = int(header_parts[0])
        height = int(header_parts[1])
        max_val = int(header_parts[2])
    except (ValueError, IndexError):
        raise ImageLoaderError("Could not parse dimensions or max color value.")

    # Return any tokens that were on the same line after max_val
    leftover_tokens = header_parts[3:]

    return magic, width, height, max_val, leftover_tokens


# --- P3 (ASCII) OPTIMIZATION ---


@jit(nopython=True, cache=True)
def _numba_parse_p3_chunk(chunk, scale_lut, current_val, in_number, in_comment):
    """
    Parses a chunk of P3 data using JIT-compiled code (Numba).

    This function operates on raw byte values (as integers 0-255) for
    maximum speed, completely avoiding Python string operations. It
    builds numbers manually from digits and handles whitespace/comments.
    """
    # Using a Python list is fast inside Numba's nopython mode
    values = []

    # Pre-calculate byte values (as constants) for JIT optimization
    B_0 = 48  # ord(b'0')
    B_9 = 57  # ord(b'9')
    B_HASH = 35  # ord(b'#')
    B_LF = 10  # ord(b'\n')

    # This is the "hot loop", compiled to machine code by Numba
    for byte_val in chunk:
        if in_comment:
            if byte_val == B_LF:  # End comment on newline
                in_comment = False
            continue

        if B_0 <= byte_val <= B_9:
            # It's a digit, build the number
            current_val = current_val * 10 + (byte_val - B_0)
            in_number = True
        elif byte_val == B_HASH:
            # Start of a comment
            in_comment = True
            # If we were building a number, finish it first
            if in_number:
                values.append(scale_lut[current_val])
                current_val = 0
                in_number = False
        elif in_number:
            # It's whitespace, and we just finished a number
            values.append(scale_lut[current_val])
            # Reset for next number
            in_number = False
            current_val = 0

        # else: it's whitespace, but we weren't in a number. Ignore.

    # Numba automatically converts the list to a numpy array on return
    return np.array(values, dtype=np.uint8), current_val, in_number, in_comment


def _process_p3_data_streamed(
    f, width: int, height: int, max_val: int, leftover_tokens: List[str]
) -> QImage:
    """
    Reads P3 (ASCII) data using the high-speed Numba parser,
    processes it with a LUT, and writes it directly into the QImage buffer.

    This function avoids creating large intermediate data structures
    (like a multi-GB list of strings) by combining parsing, scaling,
    and writing into a single pass.
    """
    img = QImage(width, height, QImage.Format.Format_RGB888)
    ptr = img.bits()
    if not ptr:
        raise ImageLoaderError("Failed to access QImage memory buffer.")

    # --- PERFORMANCE OPTIMIZATION (LUT) ---
    # Create a Look-Up Table (LUT) for scaling.
    # This replaces millions of float multiplications with fast array lookups.
    scale_factor = 255.0 / float(max_val)
    # Convert to a numpy array for fast access from the Numba-produced array
    scale_lut = np.array([int(i * scale_factor) for i in range(max_val + 1)], dtype=np.uint8)
    # --- END OPTIMIZATION ---

    expected_values = width * height * 3
    out_idx = 0
    val: int = 0

    try:
        # Process tokens leftover from the header (this part is slow
        #      Python, but it only runs for a few tokens, so it's fine).
        for token in leftover_tokens:
            if out_idx >= expected_values:
                return img
            val = int(token)
            ptr[out_idx] = scale_lut[val]  # Scale using LUT
            out_idx += 1

        # --- NEW FAST, JIT-COMPILED PARSER ---
        CHUNK_SIZE = 4 * 1024 * 1024  # Read 4MB chunks

        # Initialize parser state
        current_val = 0
        in_number = False
        in_comment = False

        """
        # Pre-calculate byte values for speed
        B_0 = ord(b'0')
        B_9 = ord(b'9')
        B_HASH = ord(b'#')
        B_LF = ord(b'\n')  # Line Feed
        """

        while True:
            # Read a raw binary chunk
            chunk_bytes = f.read(CHUNK_SIZE)
            if not chunk_bytes:
                break  # End of file

            # Convert to numpy array (fast, no-copy)
            chunk_np = np.frombuffer(chunk_bytes, dtype=np.uint8)

            # Call the JIT-compiled function. This is the "hot" part.
            # (Note: First run will be slow due to JIT compilation)
            values_array, current_val, in_number, in_comment = _numba_parse_p3_chunk(
                chunk_np, scale_lut, current_val, in_number, in_comment
            )

            num_vals = values_array.shape[0]
            if num_vals == 0:
                continue

            vals_to_write = num_vals
            if out_idx + num_vals > expected_values:
                vals_to_write = expected_values - out_idx

            if vals_to_write <= 0:
                break

            ptr[out_idx : out_idx + vals_to_write] = values_array[:vals_to_write]
            out_idx += vals_to_write
            """
            # This loop is now "cold" - it iterates over the small
            # array of numbers returned from the JIT function.
            for val in values_array:
                if out_idx >= expected_values:
                    break

                ptr[out_idx] = scale_lut[val]  # Scale using LUT
                out_idx += 1
            """

            if out_idx >= expected_values:
                break  # We have all pixels, stop reading the file
            # --- END FAST PARSER ---

            """
            for byte_val in chunk:
                if in_comment:
                    if byte_val == B_LF:
                        in_comment = False
                    continue

                if B_0 <= byte_val <= B_9:
                    # It's a digit, build the number
                    current_val = current_val * 10 + (byte_val - B_0)
                    in_number = True
                elif byte_val == B_HASH:
                    # Start of a comment
                    in_comment = True
                    # If we were building a number, finish it first
                    if in_number:
                        if out_idx >= expected_values: return img
                        ptr[out_idx] = scale_lut[current_val]
                        out_idx += 1
                        current_val = 0
                        in_number = False
                elif in_number:
                    # It's whitespace, and we just finished a number
                    if out_idx >= expected_values: return img

                    ptr[out_idx] = scale_lut[current_val]
                    out_idx += 1

                    # Reset for next number
                    in_number = False
                    current_val = 0

                # else: it's whitespace, but we weren't in a number. Ignore.
                """

        # Final check if we found enough data
        if out_idx < expected_values:
            raise ImageLoaderError(
                f"Not enough data in P3 file. Expected {expected_values} values, found {out_idx}."
            )

        return img

    except IndexError:
        raise ImageLoaderError(
            f"Error parsing P3: A value in the file exceeds the declared max_val {max_val}."
        )
    except Exception as e:
        raise ImageLoaderError(f"Error processing P3 data: {e}")


# --- P6 (BINARY) OPTIMIZATION ---


def _process_p6_data_chunked(f, width: int, height: int, max_val: int, bpc: int) -> QImage:
    """
    Reads P6 (binary) data in chunks and processes it on-the-fly
    directly into the QImage buffer to minimize memory usage.
    Uses a high-performance LUT or a direct f.readinto() fast path.
    """
    img = QImage(width, height, QImage.Format.Format_RGB888)
    ptr = img.bits()
    if not ptr:
        raise ImageLoaderError("Failed to access QImage memory buffer.")

    expected_bytes_out = width * height * 3

    # --- PERFORMANCE OPTIMIZATION 1: FAST PATH ---
    # If the data is 8-bit (bpc=1) and max_val is 255, no scaling
    # is needed. We can read the data directly into the QImage buffer.
    # This is the fastest possible way to load this common format.
    if bpc == 1 and max_val == 255:
        # f.readinto() reads directly into the memory buffer 'ptr'
        bytes_read = f.readinto(ptr)
        if bytes_read < expected_bytes_out:
            raise ImageLoaderError(
                f"Incomplete data in P6 file. Expected {expected_bytes_out} bytes, "
                f"read {bytes_read}."
            )
        return img
    # --- END FAST PATH ---

    # --- PERFORMANCE OPTIMIZATION 2: LUT ---
    # For all other cases (16-bit or 8-bit requiring scaling),
    # we create a Look-Up Table.
    scale_factor = 255.0 / float(max_val)
    scale_lut = np.array([int(i * scale_factor) for i in range(max_val + 1)], dtype=np.uint8)
    # --- END LUT - --

    CHUNK_SIZE = 1024 * 1024  # 1MB chunk
    if bpc == 2:
        # Ensure we read an even number of bytes for 16-bit data
        CHUNK_SIZE = (CHUNK_SIZE // 2) * 2

    out_idx = 0

    while True:
        chunk = f.read(CHUNK_SIZE)
        if not chunk:
            break  # End of file

        try:
            if bpc == 1:
                # 8-bit data (with scaling)
                for val_in in chunk:
                    if out_idx >= expected_bytes_out:
                        break
                    ptr[out_idx] = scale_lut[val_in]  # Scale using LUT
                    out_idx += 1
            else:
                # 16-bit data
                # struct.iter_unpack is a fast, C-optimized iterator
                # for (val_in,) in struct.iter_unpack('>H', chunk):
                # '>H' = Big-Endian Unsigned Short
                # Switched to simpler loop, iter_unpack seemed to have issues
                for i in range(0, len(chunk), 2):
                    if out_idx >= expected_bytes_out:
                        break
                    val_in = (chunk[i] << 8) | chunk[i + 1]  # Manual Big-Endian unpack
                    ptr[out_idx] = scale_lut[val_in]  # Scale using LUT
                    out_idx += 1

        except IndexError:
            raise ImageLoaderError(
                f"Error parsing P6: Value {val_in} is out of range for max_val {max_val}."
            )
        except Exception as e:
            raise ImageLoaderError(f"Error processing P6 data chunk: {e}")

    # Final verification
    if out_idx < expected_bytes_out:
        raise ImageLoaderError(
            f"Incomplete data in P6 file. Expected {expected_bytes_out} bytes, "
            f"processed {out_idx}."
        )

    return img
