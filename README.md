# Tk Function Plotter
![Demo](demo.gif)
A lightweight desktop function plotter built with Python and Tkinter. Plot up to 25 functions at once, with automatic detection of roots, intercepts, and intersection points, live cursor coordinates, and smooth pan and zoom.

<!-- Add a screenshot here, e.g. ![Screenshot](docs/screenshot.png) -->

## Features

- **Multiple functions:** plot up to 25 functions simultaneously, each with its own color
- - **Scrollable function list:** smoothly scroll through all added functions using the mouse wheel or scrollbar
- **Automatic analysis:**
  - x-intercepts (roots), including tangent roots such as `x^2`
  - y-intercept
  - intersection points between any two functions, labeled with coordinates
- **Robust rendering:** asymptotes (`1/x`, `tan(x)`) and domain gaps (`sqrt(x)`, `ln(x)`) are handled without false roots or stray connecting lines
- **Interactive canvas:**
  - drag to pan
  - mouse wheel to zoom, centered on the cursor
  - live `X / Y` cursor coordinates
  - press `R` (or click **Reset (R)**) to reset the view
- **Adaptive grid:** grid spacing and labels adjust automatically to the zoom level, including fractional steps
- **Friendly input:** natural notation such as `2x`, `2(x+1)`, `x^2`, `|x-3|`, `√x`, and `π`, with inline error messages
- **Safe expression parser:** expressions are parsed with Python's `ast` module and evaluated through a whitelist. `eval` is never used on user input.
- **No dependencies:** only the Python standard library

## Requirements

- Python 3.8 or newer
- Tkinter (included with most Python installers; on Debian/Ubuntu run `sudo apt install python3-tk`)

## Getting Started

Windows users can download the latest build from the [Releases](https://github.com/ybk656/tk-function-plotter/releases) page. No Python installation required.

To run from source (any platform):

```bash
git clone https://github.com/ybk656/tk-function-plotter.git
cd tk-function-plotter
python function_plotter.py
```


## Usage

1. Click **+ Add Function** to add a function row, then type an expression in `x`.
2. A green `✓` means the expression is valid. A yellow `!` shows an error message under the row.
3. Use the toolbar buttons (`√`, `|x|`, `sin()`, `π`, ...) to insert symbols into the last edited row.
4. Click `✕` on a row to remove that function.
5.Use the mouse wheel or drag the scrollbar over the function list to navigate through all added functions.

### Expression syntax

| Feature | Examples |
| --- | --- |
| Operators | `+  -  *  /  ^  %` and `÷  ×` |
| Implicit multiplication | `2x`, `2(x+1)`, `(x+1)(x-1)`, `x sin(x)` written as `xsin(x)` |
| Absolute value | `\|x-3\|` or `abs(x)` |
| Square / cube root | `sqrt(x)`, `√x`, `√(x+1)`, `cbrt(x)` |
| Trigonometry | `sin cos tan cot sec csc` |
| Inverse and hyperbolic | `asin acos atan` (`arcsin ...`), `sinh cosh tanh` |
| Logarithms and exponentials | `ln(x)`, `log(x)` (base 10), `log2(x)`, `exp(x)` |
| Rounding and others | `floor ceil round fact` |
| Constants | `pi` / `π`, `e`, `tau` |
| Decimal separator | `.` or `,` |

Turkish aliases are also accepted: `kok` / `kök` (square root), `kupkok` (cube root), `mutlak` (absolute value), `taban` (floor), `tavan` (ceiling).

Negative bases with odd-denominator fractional exponents return real values, so `x^(1/3)` at `x = -8` gives `-2`.

### Keyboard and mouse

| Action | Control |
| --- | --- |
| Pan | Click and drag |
| Zoom in / out | Mouse wheel |
| Reset view | `R` or the **Reset (R)** button |

## How It Works

- **Parsing:** user input is normalized (implicit multiplication, `|x|`, `√`, `^`), parsed into an AST, and compiled into a closure. Only whitelisted node types, functions, and constants are allowed, so anything else is rejected.
- **Root and intersection finding:** the curve is sampled across the visible range. Sign changes are refined with bisection and accepted only if the value is truly near zero, which filters out asymptotes. Tangent roots are found by ternary search on `|f(x)|`.
- **Rendering:** drawing is throttled with `after()` so panning and zooming stay responsive, and line segments are split at discontinuities.

## Project Structure

```
.
├── function_plotter.py   # application and math core
└── README.md
```

The math core (expression parsing, root finding) is independent of Tkinter and can be imported and tested on its own.

## Roadmap

- Export the plot as PNG
- Save and load function lists
- Dark theme
- Nested absolute values

## Contributing

Issues and pull requests are welcome. For larger changes, please open an issue first to discuss what you would like to change.

## License

Released under the MIT License. See `LICENSE` for details.
