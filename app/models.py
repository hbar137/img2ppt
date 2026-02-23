from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ShapeType(str, Enum):
    rectangle = "rectangle"
    rounded_rectangle = "rounded_rectangle"
    oval = "oval"
    triangle = "triangle"
    diamond = "diamond"
    right_arrow = "right_arrow"
    left_arrow = "left_arrow"
    up_arrow = "up_arrow"
    down_arrow = "down_arrow"
    left_right_arrow = "left_right_arrow"
    pentagon = "pentagon"
    hexagon = "hexagon"
    star = "star"
    cloud = "cloud"
    line = "line"
    text_box = "text_box"
    flowchart_process = "flowchart_process"
    flowchart_decision = "flowchart_decision"
    flowchart_terminator = "flowchart_terminator"


class Color(BaseModel):
    r: int = Field(ge=0, le=255)
    g: int = Field(ge=0, le=255)
    b: int = Field(ge=0, le=255)


class BorderProperties(BaseModel):
    color: Color = Field(default_factory=lambda: Color(r=0, g=0, b=0))
    width_pt: float = Field(default=1.0, ge=0)


class TextProperties(BaseModel):
    content: str
    font_size_pt: float = Field(default=12.0, ge=1)
    font_color: Color = Field(default_factory=lambda: Color(r=0, g=0, b=0))
    bold: bool = False
    alignment: str = Field(default="center")  # "left", "center", "right"


class Shape(BaseModel):
    shape_type: ShapeType
    x_px: float
    y_px: float
    width_px: float = 0
    height_px: float = 0
    end_x_px: Optional[float] = None  # for lines
    end_y_px: Optional[float] = None  # for lines
    fill_color: Optional[Color] = None
    border: Optional[BorderProperties] = None
    text: Optional[TextProperties] = None
    rotation_degrees: float = 0


class ImageAnalysisResult(BaseModel):
    image_width_px: int
    image_height_px: int
    shapes: list[Shape]
