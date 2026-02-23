import io

from pptx import Presentation
from pptx.enum.shapes import MSO_CONNECTOR_TYPE, MSO_SHAPE
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt
from pptx.dml.color import RGBColor

from app.config import SLIDE_HEIGHT_INCHES, SLIDE_WIDTH_INCHES
from app.models import ImageAnalysisResult, Shape, ShapeType, TextProperties

SHAPE_TYPE_MAP = {
    ShapeType.rectangle: MSO_SHAPE.RECTANGLE,
    ShapeType.rounded_rectangle: MSO_SHAPE.ROUNDED_RECTANGLE,
    ShapeType.oval: MSO_SHAPE.OVAL,
    ShapeType.triangle: MSO_SHAPE.ISOSCELES_TRIANGLE,
    ShapeType.diamond: MSO_SHAPE.DIAMOND,
    ShapeType.right_arrow: MSO_SHAPE.RIGHT_ARROW,
    ShapeType.left_arrow: MSO_SHAPE.LEFT_ARROW,
    ShapeType.up_arrow: MSO_SHAPE.UP_ARROW,
    ShapeType.down_arrow: MSO_SHAPE.DOWN_ARROW,
    ShapeType.left_right_arrow: MSO_SHAPE.LEFT_RIGHT_ARROW,
    ShapeType.pentagon: MSO_SHAPE.REGULAR_PENTAGON,
    ShapeType.hexagon: MSO_SHAPE.HEXAGON,
    ShapeType.star: MSO_SHAPE.STAR_5_POINT,
    ShapeType.cloud: MSO_SHAPE.CLOUD,
    ShapeType.flowchart_process: MSO_SHAPE.FLOWCHART_PROCESS,
    ShapeType.flowchart_decision: MSO_SHAPE.FLOWCHART_DECISION,
    ShapeType.flowchart_terminator: MSO_SHAPE.FLOWCHART_TERMINATOR,
}

ALIGNMENT_MAP = {
    "left": PP_ALIGN.LEFT,
    "center": PP_ALIGN.CENTER,
    "right": PP_ALIGN.RIGHT,
}


class PPTBuilder:
    def __init__(self, analysis: ImageAnalysisResult):
        self.analysis = analysis
        self.img_w = analysis.image_width_px
        self.img_h = analysis.image_height_px
        self.prs = Presentation()
        self.prs.slide_width = Inches(SLIDE_WIDTH_INCHES)
        self.prs.slide_height = Inches(SLIDE_HEIGHT_INCHES)

    def _to_emu_x(self, px: float) -> int:
        return int((px / self.img_w) * Inches(SLIDE_WIDTH_INCHES))

    def _to_emu_y(self, py: float) -> int:
        return int((py / self.img_h) * Inches(SLIDE_HEIGHT_INCHES))

    def _to_emu_w(self, px: float) -> int:
        return int((px / self.img_w) * Inches(SLIDE_WIDTH_INCHES))

    def _to_emu_h(self, py: float) -> int:
        return int((py / self.img_h) * Inches(SLIDE_HEIGHT_INCHES))

    def _apply_text(self, shape, text: TextProperties):
        tf = shape.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.text = text.content
        p.alignment = ALIGNMENT_MAP.get(text.alignment, PP_ALIGN.CENTER)
        run = p.runs[0] if p.runs else p.add_run()
        if not p.runs:
            run.text = text.content
        run.font.size = Pt(text.font_size_pt)
        run.font.color.rgb = RGBColor(text.font_color.r, text.font_color.g, text.font_color.b)
        run.font.bold = text.bold

    def _add_autoshape(self, slide, shape_data: Shape):
        mso_shape = SHAPE_TYPE_MAP.get(shape_data.shape_type, MSO_SHAPE.RECTANGLE)
        left = self._to_emu_x(shape_data.x_px)
        top = self._to_emu_y(shape_data.y_px)
        width = self._to_emu_w(shape_data.width_px)
        height = self._to_emu_h(shape_data.height_px)

        # Ensure minimum size
        width = max(width, Emu(1))
        height = max(height, Emu(1))

        sp = slide.shapes.add_shape(mso_shape, left, top, width, height)

        if shape_data.fill_color:
            sp.fill.solid()
            sp.fill.fore_color.rgb = RGBColor(
                shape_data.fill_color.r, shape_data.fill_color.g, shape_data.fill_color.b
            )
        else:
            sp.fill.background()

        if shape_data.border:
            sp.line.color.rgb = RGBColor(
                shape_data.border.color.r, shape_data.border.color.g, shape_data.border.color.b
            )
            sp.line.width = Pt(shape_data.border.width_pt)
        else:
            sp.line.fill.background()

        if shape_data.rotation_degrees:
            sp.rotation = shape_data.rotation_degrees

        if shape_data.text:
            self._apply_text(sp, shape_data.text)

    def _add_line(self, slide, shape_data: Shape):
        begin_x = self._to_emu_x(shape_data.x_px)
        begin_y = self._to_emu_y(shape_data.y_px)
        end_x = self._to_emu_x(shape_data.end_x_px if shape_data.end_x_px is not None else shape_data.x_px)
        end_y = self._to_emu_y(shape_data.end_y_px if shape_data.end_y_px is not None else shape_data.y_px)

        connector = slide.shapes.add_connector(
            MSO_CONNECTOR_TYPE.STRAIGHT, begin_x, begin_y, end_x, end_y
        )

        if shape_data.border:
            connector.line.color.rgb = RGBColor(
                shape_data.border.color.r, shape_data.border.color.g, shape_data.border.color.b
            )
            connector.line.width = Pt(shape_data.border.width_pt)
        elif shape_data.fill_color:
            connector.line.color.rgb = RGBColor(
                shape_data.fill_color.r, shape_data.fill_color.g, shape_data.fill_color.b
            )
        else:
            connector.line.color.rgb = RGBColor(0, 0, 0)
            connector.line.width = Pt(1.0)

    def _add_textbox(self, slide, shape_data: Shape):
        left = self._to_emu_x(shape_data.x_px)
        top = self._to_emu_y(shape_data.y_px)
        width = self._to_emu_w(shape_data.width_px) if shape_data.width_px else Inches(2)
        height = self._to_emu_h(shape_data.height_px) if shape_data.height_px else Inches(0.5)

        width = max(width, Emu(1))
        height = max(height, Emu(1))

        txbox = slide.shapes.add_textbox(left, top, width, height)

        if shape_data.text:
            self._apply_text(txbox, shape_data.text)

    def build(self) -> bytes:
        # Use blank layout (index 6)
        try:
            layout = self.prs.slide_layouts[6]
        except IndexError:
            layout = self.prs.slide_layouts[len(self.prs.slide_layouts) - 1]

        slide = self.prs.slides.add_slide(layout)

        for shape_data in self.analysis.shapes:
            if shape_data.shape_type == ShapeType.line:
                self._add_line(slide, shape_data)
            elif shape_data.shape_type == ShapeType.text_box:
                self._add_textbox(slide, shape_data)
            else:
                self._add_autoshape(slide, shape_data)

        buf = io.BytesIO()
        self.prs.save(buf)
        return buf.getvalue()


def generate_pptx(analysis: ImageAnalysisResult) -> bytes:
    builder = PPTBuilder(analysis)
    return builder.build()
