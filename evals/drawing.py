"""The few shapes the pictures of the README are made of, as SVG without any library."""

from collections.abc import Iterator
from contextlib import contextmanager
from html import escape

WIDTH = 860
MARGIN = 28

# A card with its own background: the picture follows the system of the reader, the page around it may not.
STYLE = """
text{font:14px system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;fill:#1f2328}
.title{font-size:18px;font-weight:600}.label{font-weight:600}.hint{font-size:13px;fill:#59636e}
.mono{font:12.5px ui-monospace,SFMono-Regular,Menlo,Consolas,monospace}
.inside{fill:#fff;font-weight:600;font-size:12.5px}
.card{fill:#fff;stroke:#d1d9e0}.panel{fill:#f6f8fa;stroke:#d1d9e0}.line{stroke:#8c959f;fill:none;stroke-width:1.5}
.orange{fill:#f47230}.blue{fill:#257de0}.aqua{fill:#00b894}.gray{fill:#8c959f}
@media(prefers-color-scheme:dark){
text{fill:#e6edf3}.hint{fill:#9198a1}
.card{fill:#0d1117;stroke:#3d444d}.panel{fill:#151b23;stroke:#3d444d}.line{stroke:#7d8590}
.orange{fill:#e76624}.blue{fill:#338ced}.aqua{fill:#00a888}.gray{fill:#656c76}
}"""


class Drawing:
    def __init__(self, description: str) -> None:
        self._description = description
        self._parts: list[str] = []
        self._shift = (0.0, 0.0)

    @contextmanager
    def moved(self, x: float, y: float) -> Iterator[None]:
        before = self._shift
        self._shift = (before[0] + x, before[1] + y)
        yield
        self._shift = before

    def text(self, x: float, y: float, text: str, style: str = "", anchor: str = "start") -> None:
        left, top = self._shift
        self._parts.append(
            f'<text x="{left + x:g}" y="{top + y:g}" class="{style}" text-anchor="{anchor}">{escape(text)}</text>'
        )

    def box(self, x: float, y: float, width: float, height: float, style: str, corner: float = 6) -> None:
        left, top = self._shift
        self._parts.append(
            f'<rect x="{left + x:g}" y="{top + y:g}" width="{width:g}" height="{height:g}" rx="{corner:g}" '
            f'class="{style}"/>'
        )

    def bar(self, x: float, y: float, width: float, height: float, style: str) -> None:
        """Square where it starts, round where the value ends."""
        left, top = self._shift
        corner = min(4.0, width / 2)
        self._parts.append(
            f'<path class="{style}" d="M{left + x:g} {top + y:g}h{width - corner:g}q{corner:g} 0 {corner:g} {corner:g}'
            f'v{height - 2 * corner:g}q0 {corner:g} -{corner:g} {corner:g}h-{width - corner:g}z"/>'
        )

    def arrow(self, x: float, y: float, to_x: float, to_y: float) -> None:
        left, top = self._shift
        end_x, end_y = left + to_x, top + to_y
        head = f"M{end_x - 6:g} {end_y - 4:g}L{end_x:g} {end_y:g}L{end_x - 6:g} {end_y + 4:g}"
        if to_x == x:
            head = f"M{end_x - 4:g} {end_y - 6:g}L{end_x:g} {end_y:g}L{end_x + 4:g} {end_y - 6:g}"
        self._parts.append(f'<path class="line" d="M{left + x:g} {top + y:g}L{end_x:g} {end_y:g}{head}"/>')

    def svg(self, height: float) -> str:
        """Plain ASCII: other letters are written as numbers."""
        text = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {height:g}" width="{WIDTH}" role="img">'
            f"<title>{escape(self._description)}</title><style>{STYLE}</style>"
            f'<rect x=".5" y=".5" width="{WIDTH - 1}" height="{height - 1:g}" rx="10" class="card"/>'
            f"{''.join(self._parts)}</svg>\n"
        )
        return text.encode("ascii", "xmlcharrefreplace").decode()
