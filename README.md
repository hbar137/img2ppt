# img2ppt - Image to PowerPoint Converter

A web application that converts images of diagrams into editable PowerPoint presentations using Claude AI vision. Upload or paste a screenshot of a flowchart, architecture diagram, or any visual with shapes, and get a `.pptx` file with fully editable, properly positioned shapes, colors, and text.

## How It Works

1. **Upload** an image (drag-and-drop, file picker, or Ctrl+V paste)
2. **Select a Claude model** (Sonnet 4.6, Opus 4.6, or Haiku 4.5)
3. **Click Convert** — the image is resized and sent to Claude AI for analysis
4. **Claude extracts** all shapes with their coordinates, colors, borders, and text
5. **python-pptx** generates an editable PowerPoint with the extracted shapes
6. **Download** the `.pptx` and edit it in PowerPoint, Google Slides, or LibreOffice

## Features

- **Drag-and-drop, file browse, or clipboard paste** for image input
- **Real-time progress** via Server-Sent Events with a time-based progress bar
- **Multiple Claude models** — choose between Opus (most accurate), Sonnet (balanced), or Haiku (fastest)
- **18+ shape types** — rectangles, rounded rectangles, ovals, arrows, diamonds, lines, text boxes, flowchart elements, and more
- **Full shape properties** — fill colors, border colors/widths, text content, font size, bold, alignment, rotation
- **Canvas thumbnail preview** — see a rendered preview of extracted shapes before downloading
- **Shapes table** — inspect every extracted shape with its type, position, size, fill, and text
- **Editable output** — every shape in the PPT is a native PowerPoint object, not an image

## Architecture

```
Browser                          Server (FastAPI)
  │                                   │
  │  POST /api/convert (image)        │
  │──────────────────────────────────>│
  │                                   │── Resize image (384px max, JPEG)
  │  SSE: progress "Analyzing..."     │
  │<──────────────────────────────────│── Call Claude CLI with image
  │                                   │   (claude -p - --tools Read)
  │  SSE: progress "Found N shapes"   │
  │<──────────────────────────────────│── Parse JSON → Pydantic models
  │                                   │
  │  SSE: shapes [{...}, ...]         │── Convert shapes → python-pptx
  │<──────────────────────────────────│
  │                                   │
  │  SSE: complete {pptx_base64}      │── Base64-encode PPTX
  │<──────────────────────────────────│
  │                                   │
  │  Render table + thumbnail         │
  │  Create download blob             │
  └───────────────────────────────────┘
```

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Backend | Python 3.12, FastAPI, Uvicorn |
| AI Vision | Claude Code CLI (Opus 4.6 / Sonnet 4.6 / Haiku 4.5) |
| PPT Generation | python-pptx |
| Image Processing | Pillow |
| Frontend | Vanilla HTML / CSS / JavaScript |
| Deployment | Docker, Docker Compose |

## Project Structure

```
img2ppt/
├── app/
│   ├── __init__.py
│   ├── config.py          # Model map, slide dimensions, limits
│   ├── models.py          # Pydantic models: Shape, Color, TextProperties, etc.
│   ├── vision.py          # Claude CLI integration, image resize, JSON parsing
│   ├── ppt_builder.py     # python-pptx generation, coordinate conversion
│   └── main.py            # FastAPI app, SSE streaming endpoint
├── static/
│   ├── index.html         # Single-page UI
│   ├── style.css          # Styling
│   └── script.js          # Upload, SSE parsing, canvas rendering, download
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── .gitignore
├── .dockerignore
└── README.md
```

## Setup

### Prerequisites

- Python 3.12+
- [Claude Code CLI](https://docs.anthropic.com/en/docs/claude-code) installed and authenticated (`claude /login`)
- A Claude Max subscription (the app uses the CLI binary, not API keys)

### Local Development

```bash
# Clone the repo
git clone https://github.com/hbar137/img2ppt.git
cd img2ppt

# Create virtual environment
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Run the server
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Open http://localhost:8000 in your browser.

### Docker Deployment

The Docker setup mounts the Claude CLI binary and credentials from the host machine.

1. **Edit `docker-compose.yml`** to point to your Claude CLI binary and credentials:

```yaml
volumes:
  - /path/to/claude/binary:/usr/local/bin/claude:ro
  - /path/to/.claude/.credentials.json:/home/appuser/.claude/.credentials.json:ro
```

2. **Find your Claude CLI binary:**

```bash
which claude
# or check: ls ~/.local/share/claude/versions/
```

3. **Build and run:**

```bash
docker compose up -d --build
```

4. **Access** at http://localhost:3043

## Supported Shape Types

| Shape Type | PPT Mapping |
|-----------|-------------|
| `rectangle` | MSO_SHAPE.RECTANGLE |
| `rounded_rectangle` | MSO_SHAPE.ROUNDED_RECTANGLE |
| `oval` | MSO_SHAPE.OVAL |
| `triangle` | MSO_SHAPE.ISOSCELES_TRIANGLE |
| `diamond` | MSO_SHAPE.DIAMOND |
| `right_arrow` | MSO_SHAPE.RIGHT_ARROW |
| `left_arrow` | MSO_SHAPE.LEFT_ARROW |
| `up_arrow` | MSO_SHAPE.UP_ARROW |
| `down_arrow` | MSO_SHAPE.DOWN_ARROW |
| `left_right_arrow` | MSO_SHAPE.LEFT_RIGHT_ARROW |
| `pentagon` | MSO_SHAPE.PENTAGON |
| `hexagon` | MSO_SHAPE.HEXAGON |
| `star` | MSO_SHAPE.STAR_5_POINT |
| `cloud` | MSO_SHAPE.CLOUD |
| `line` | MSO_CONNECTOR.STRAIGHT |
| `text_box` | slide.shapes.add_textbox |
| `flowchart_process` | MSO_SHAPE.FLOWCHART_PROCESS |
| `flowchart_decision` | MSO_SHAPE.FLOWCHART_DECISION |
| `flowchart_terminator` | MSO_SHAPE.FLOWCHART_TERMINATOR |

## How the AI Pipeline Works

1. **Image Resize** — The uploaded image is resized to 384px max dimension and saved as JPEG (quality 60) to reduce processing time
2. **Claude CLI Call** — The CLI is invoked with `--tools Read` so Claude can read the image file, plus a system prompt instructing it to return structured JSON
3. **Coordinate Scaling** — Claude reports coordinates in resized-image pixels; these are scaled back to original image dimensions, then converted to PowerPoint EMUs (English Metric Units)
4. **Shape Generation** — Each shape is mapped to a native PowerPoint shape type with fill color, border, text formatting, and rotation
5. **Streaming Results** — Progress, shapes data, and the final PPTX are streamed to the browser via SSE for real-time feedback

## Configuration

Key settings in `app/config.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `SLIDE_WIDTH_INCHES` | 10.0 | PowerPoint slide width |
| `SLIDE_HEIGHT_INCHES` | 7.5 | PowerPoint slide height |
| `MAX_IMAGE_SIZE` | 5 MB | Maximum upload file size |
| `MAX_TOKENS` | 8192 | Maximum tokens for Claude response |

Key settings in `app/vision.py`:

| Setting | Default | Description |
|---------|---------|-------------|
| `CLAUDE_CODE_TIMEOUT` | 600s | CLI timeout (10 minutes) |
| `MAX_DIMENSION` | 384px | Max image dimension sent to Claude |

## License

MIT
