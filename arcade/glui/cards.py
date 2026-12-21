from functools import lru_cache

from OpenGL import GL as gl

from arcade.glui.font import Font
from arcade.glui.opengl import fs_emu_blending
from arcade.glui.texture import Texture
from fsui.qt import QColor, QFont, QFontMetricsF, QImage, QPainter, QPen, QPointF, QRectF

CARD_BASE = -0.5
COVER_SIZE = (480, 640)
LABEL_SIZE = (384, 160)
LABEL_WIDTH = 0.62
LABEL_BORDER = 6
LABEL_RADIUS = 28
LABEL_PADDING = 22
LABEL_MAX_FONT_SIZE = 72
LABEL_BACKGROUND = QColor(14, 14, 14, 235)
LABEL_BORDER_COLOR = QColor(153, 153, 153)
LABEL_TEXT_COLOR = QColor(235, 235, 235)


def render_card_texture(texture, x, y, width, height):
    """Draws a texture on a card, and its reflection below the card."""
    texture.bind()
    reflection_y = 2 * CARD_BASE - y
    for color, bottom, top in [(0.33, reflection_y, reflection_y - height), (1.0, y, y + height)]:
        gl.glBegin(gl.GL_QUADS)
        gl.glColor3f(color, color, color)
        gl.glTexCoord2f(0.0, 1.0)
        gl.glVertex2f(x, bottom)
        gl.glTexCoord2f(1.0, 1.0)
        gl.glVertex2f(x + width, bottom)
        gl.glTexCoord2f(1.0, 0.0)
        gl.glVertex2f(x + width, top)
        gl.glTexCoord2f(0.0, 0.0)
        gl.glVertex2f(x, top)
        gl.glEnd()


def render_card_label(text, width, height, color=LABEL_TEXT_COLOR):
    """Draws a card's title in a frame in the middle of the card."""
    label_width = width * LABEL_WIDTH
    label_height = label_width * LABEL_SIZE[1] / LABEL_SIZE[0]
    fs_emu_blending(True)
    gl.glPolygonOffset(0.0, -2.0)
    gl.glEnable(gl.GL_POLYGON_OFFSET_FILL)
    render_card_texture(
        get_label_texture(text.upper(), color.name()),
        -label_width / 2.0,
        CARD_BASE + (height - label_height) / 2.0,
        label_width,
        label_height,
    )
    gl.glPolygonOffset(0.0, 0.0)
    gl.glDisable(gl.GL_POLYGON_OFFSET_FILL)


@lru_cache(maxsize=None)
def get_label_texture(text, color):
    image = create_label_image(text, QColor(color), Font.title_font.font)
    return Texture(int(Texture.load(image)), size=LABEL_SIZE)


def create_label_image(text, color, font):
    width, height = LABEL_SIZE
    image = QImage(width, height, QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(QColor(0, 0, 0, 0))
    painter = QPainter(image)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(QPen(LABEL_BORDER_COLOR, LABEL_BORDER))
    painter.setBrush(LABEL_BACKGROUND)
    inset = LABEL_BORDER / 2
    painter.drawRoundedRect(
        QRectF(inset, inset, width - LABEL_BORDER, height - LABEL_BORDER),
        LABEL_RADIUS,
        LABEL_RADIUS,
    )
    lines, font_size = fit_label(text, font, width - 2 * LABEL_PADDING, height - 2 * LABEL_PADDING)
    font = QFont(font)
    font.setPixelSize(font_size)
    metrics = QFontMetricsF(font)
    painter.setFont(font)
    painter.setPen(color)
    y = (height - metrics.height() * len(lines)) / 2 + metrics.ascent()
    for line in lines:
        painter.drawText(QPointF((width - metrics.horizontalAdvance(line)) / 2, y), line)
        y += metrics.height()
    painter.end()
    return image


def fit_label(text, font, width, height):
    """The text on one line or two, whichever allows the larger font, and this font's size."""
    font = QFont(font)
    font.setPixelSize(LABEL_MAX_FONT_SIZE)
    metrics = QFontMetricsF(font)
    words = text.split()
    layouts = [[text]]
    layouts += [[" ".join(words[:i]), " ".join(words[i:])] for i in range(1, len(words))]

    def scale(lines):
        line_width = max(metrics.horizontalAdvance(line) for line in lines)
        return min(1.0, width / max(line_width, 1.0), height / (metrics.height() * len(lines)))

    lines = max(layouts, key=scale)
    return lines, max(1, int(LABEL_MAX_FONT_SIZE * scale(lines)))
