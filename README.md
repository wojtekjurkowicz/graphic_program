# Python Graphics Editor & Image Processing Tool

A comprehensive GUI application for Computer Graphics tasks, built with Python, PySide6, NumPy, and Numba. This project combines vector graphics editing, 3D color model visualization, and high-performance raster image processing into a single application.

## Features

### 1. Vector Graphics Editor
- **Primitives:** Draw Lines (Bresenham algorithm), Circles (Midpoint algorithm), and Rectangles.
- **Manipulation:** Select, move, and edit existing shapes using interactive control points (handles).
- **File I/O:** Save and load vector scenes using JSON format.

### 2. Image Processing (Raster)
- **High-Performance Loading:** Custom PPM (P3/P6) loader optimized with Numba JIT and NumPy for efficient parsing, alongside standard JPEG/PNG support.
- **Point Operations:** Brightness adjustment, Grayscale conversion (Average & Luminance), and arithmetic operations on channels.
- **Filters & Convolutions:**
  - Smoothing (Mean), Median (Noise reduction), and Gaussian Blur.
  - Edge Detection (Sobel operator).
  - High-Pass filtering (Sharpening).
  - Custom Kernel support for user-defined 3x3 convolution matrices.
- **Histogram Operations:**
  - Histogram Stretching (Normalization).
  - Histogram Equalization (CDF-based).
- **Binarization (Thresholding):**
  - Manual thresholding via slider.
  - Percent Black Selection (automated threshold based on cumulative histogram).
  - Iterative Mean Selection (IsoData algorithm).

### 3. 3D Visualization
- **RGB Cube:** Interactive 3D rotating cube representing the RGB color space.
- **HSV Cone:** Interactive 3D rotating cone representing the HSV color model.
- **Visualization Features:**
  - Real-time rotation using mouse controls.
  - Cross-section slicing to visualize internal color planes.
  - Orthographic projection rendering.

### 4. Color Utilities
- **Color Converter:** Real-time bidirectional conversion between RGB and CMYK color models with value synchronization.

## Tech Stack

- **Language:** Python 3.10+
- **GUI Framework:** PySide6 (Qt for Python)
- **Math & Arrays:** NumPy
- **Optimization:** Numba (JIT compilation for high-performance loops)
- **Code Quality:** Black, Isort, Flake8, Pre-commit

## Installation

1. Clone the repository:
    ```bash
    git clone [https://github.com/wojtekjurkowicz/graphic_program.git](https://github.com/your-username/graphics-editor.git)
    cd graphic_program
    ```
2. Create and activate a virtual environment (recommended):
    ```bash
    # Windows
    python -m venv venv
    venv\Scripts\activate

    # Linux/macOS
    python3 -m venv venv
    source venv/bin/activate
    ```
3. Install dependencies:
    ```bash
    pip install -r requirements.txt
    ```
    If the requirements file is missing, install the core libraries manually:
    ```bash
    pip install PySide6 numpy numba
    ```
4. (Optional) Setup Pre-commit hooks for development:
    ```bash
        pip install pre-commit
        pre-commit install
    ```

## Usage
To start the application, run the main entry point from the root directory:
```bash
python main.py
```

## Project Structure

- **core/**: Contains the core logic and algorithms.
  - `common_3d.py`: Base classes for 3D rendering and projection.
  - `histogram_algo.py`: Algorithms for histogram analysis and binarization.
  - `image_loader.py`: Optimized PPM/JPG file loader using Numba.
  - `image_processing.py`: Raster filters and point operations.
  - `primitives.py`: Vector shape definitions and hit-testing logic.
- **ui/**: Contains the graphical user interface components.
  - `panels/`: specialized dockable widgets for different tools (Color, Cone, Cube, Histogram, etc.).
- `canvas.py`: Main drawing surface handling painting events.
- `main_window.py`: Main application window orchestrating the UI layout.
- `main.py`: Application entry point.

## Performance Optimization

This project leverages Numba's `@jit` decorator to accelerate pixel-level manipulations and file parsing. This allows Python code to run at speeds comparable to compiled languages like C++. Note that there may be a slight delay during the very first execution of an operation as Numba compiles the functions to machine code.

## License

This project is intended for educational purposes within the scope of a Computer Graphics course.
