"""Generate VitePress pages from the current checkout with only NumPy installed."""

import inspect
import json
import re
import sys
from dataclasses import MISSING, fields, is_dataclass
from pathlib import Path
from typing import get_args

from reference_data import (
    ERRORS,
    EXAMPLES,
    GROUPS,
    METHODS,
    PARAMS,
    PROPERTIES,
    RETURNS,
    SUMMARY,
)

DOCS = Path(__file__).resolve().parent
ROOT = DOCS.parent
sys.path.insert(0, str(ROOT / "src"))

import geomio as g
from geomio.conversion import conversion_routes
from geomio.io.registry import FORMATS

REPO = "https://github.com/XiangCHEN-dvi/geomio/blob/main/"
GROUPS = {title: names.split() for title, names in GROUPS.items()}


def link(name):
    return f"[`{name}`](/api/{name})"


def block(code):
    return f"```python\n{code}\n```"


def table(headings, rows):
    def row(items):
        return "| " + " | ".join(str(x).replace("|", r"\|") for x in items) + " |"

    return "\n".join([row(headings), row(["---"] * len(headings)), *map(row, rows)])


def signature(obj):
    text = str(inspect.signature(obj))
    for alias in ("FieldKind", "Family"):
        text = text.replace(str(getattr(g, alias)).removeprefix("typing."), alias)
    text = re.sub(r"geomio\.geometry\.\w+\.|pathlib\.|typing\.", "", text)
    text = text.replace("numpy.", "np.").replace(
        "Optional[FieldKind]", "FieldKind | None"
    )
    text = text.replace("Union[Family, type[Geometry]]", "Family | type[Geometry]")
    return re.sub(r"(?<=: )'([^']+)'", r"\1", text)


def declaration(name, obj):
    sig = signature(obj)
    if inspect.isclass(obj):
        sig = sig.removesuffix(" -> None")
    if len(name) + len(sig) > 66:
        # Split only before real parameters, never inside a tuple or generic.
        names = "|".join(inspect.signature(obj).parameters)
        args, suffix = sig[1:].rsplit(")", 1)
        args = re.sub(rf", (?=(?:\*{{1,2}}|(?:{names})\b))", ",\n    ", args)
        sig = f"(\n    {args},\n){suffix}"
    return f"geomio.{name}{sig}"


def parameters(name, obj):
    attrs = {f.name: f for f in fields(obj)} if is_dataclass(obj) else {}
    for p in inspect.signature(obj).parameters.values():
        key = f"{name}.{p.name}"
        desc = PARAMS[key] if key in PARAMS else PARAMS[p.name]
        label = p.name
        if p.kind == p.VAR_KEYWORD:
            label = "**" + label
            default = "—"
        elif p.default is p.empty:
            default = "Required"
        else:
            field = attrs.get(p.name)
            if field and field.default_factory is not MISSING:
                value = field.default_factory()
                if p.name == "direction":
                    default = "`np.eye(3)`"
                else:
                    default = (
                        f"`{value.tolist() if hasattr(value, 'tolist') else value!r}`"
                    )
            else:
                default = f"`{p.default!r}`"
        if p.kind == p.KEYWORD_ONLY:
            desc += " Keyword-only."
        yield f"`{label}`", default, desc


def class_info(cls):
    parts = []
    hierarchy = [c.__name__ for c in reversed(cls.__mro__) if c.__name__ in g.__all__]
    if len(hierarchy) > 1:
        parts.append(
            "**Public hierarchy**  "
            + " → ".join([*map(link, hierarchy[:-1]), cls.__name__])
        )
    if inspect.isabstract(cls):
        concrete = [
            n
            for n in g.__all__
            if inspect.isclass(c := getattr(g, n))
            and issubclass(c, cls)
            and not inspect.isabstract(c)
        ]
        parts.extend(
            [
                "## Implementations",
                "This abstract class cannot be instantiated directly. Use a concrete type.",
                ", ".join(map(link, concrete)),
            ]
        )
    attrs = []
    if cls is g.Geometry:
        attrs.append(
            ("`geotype`", "The [family](/api/Family) specified by the subclass.")
        )
    if cls in (g.Point, g.Mesh):
        attrs.append(
            (
                "`positions`" if cls is g.Point else "`vertices`",
                "Coordinate array provided by the concrete class.",
            )
        )
    if is_dataclass(cls):
        attrs.append(("Instance fields", ", ".join(f"`{f.name}`" for f in fields(cls))))
    for name in ("geotype", "representation", "dimension", "cell_types"):
        value = getattr(cls, name, None)
        if isinstance(value, (str, int, dict)):
            attrs.append((f"`{name}`", f"`{value!r}`"))
    for name, _ in inspect.getmembers(cls, lambda v: isinstance(v, property)):
        attrs.append((f"`{name}`", PROPERTIES[name]))
    if attrs:
        parts.extend(["## Attributes", table(["Attribute", "Value or meaning"], attrs)])
    methods = []
    for name, fn in inspect.getmembers(cls, inspect.isfunction):
        if name.startswith("_"):
            continue
        sig = signature(fn).replace("(self, ", "(").replace("(self)", "()")
        desc = METHODS.get(name) or inspect.getdoc(fn)
        if not desc:
            raise ValueError(f"Missing method description for {cls.__name__}.{name}")
        methods.append((f"`{name}{sig}`", desc))
    if methods:
        parts.extend(
            ["## Methods", table(["Call on an instance", "Behavior"], methods)]
        )
    return parts


def operations(cls):
    targets = sorted(dst.__name__ for src, dst in conversion_routes() if src is cls)
    parts = []
    if targets:
        parts.extend(
            [
                "## Direct conversions",
                ", ".join(map(link, targets)),
                "Some routes require specific input data or options. See [conversion parameters](/guide/conversion#methods-and-options).",
            ]
        )
    formats = [
        f"`.{ext}`"
        for ext, spec in sorted(FORMATS.items())
        if cls in spec.types and spec.write
    ]
    if formats:
        parts.extend(
            [
                "## Direct export",
                ", ".join(formats),
                "Check [format restrictions](/guide/formats) for supported attributes and backend requirements.",
            ]
        )
    return parts


def example(name):
    code = EXAMPLES[name]
    return (
        "import geomio as g\n"
        + ("import numpy as np\n" if "np." in code else "")
        + "\n"
        + code
    )


def page(name, group):
    obj = getattr(g, name)
    parts = [f"# geomio.{name}", SUMMARY[name]]
    if group == "Adapters" or name == "BRep":
        parts.append("Requires the [`io` extra](/getting-started).")
    if not (inspect.isfunction(obj) or inspect.isclass(obj)):
        parts.append(block(f"{name} = Literal{list(get_args(obj))!r}"))
        if name == "FieldKind":
            parts.extend(
                [
                    "## Value semantics",
                    table(
                        ["Kind", "Interpretation"],
                        [
                            ("scalar", "One numeric value per sample."),
                            (
                                "vector",
                                "Three components per sample, on the final axis.",
                            ),
                            (
                                "density",
                                "A scalar density such as smoke concentration.",
                            ),
                            (
                                "occupancy",
                                "An occupancy mask or score. Use a threshold when extracting occupied cells.",
                            ),
                            (
                                "sdf",
                                "Signed distance. The zero level represents the surface.",
                            ),
                            ("udf", "Nonnegative unsigned distance."),
                            (
                                "tsdf",
                                "Truncated signed distance. Values saturate beyond the truncation band.",
                            ),
                        ],
                    ),
                ]
            )
        else:
            parts.extend(
                [
                    "## Default targets",
                    "Passing the current family to `convert` keeps the representation. For other families the default depends on the source.",
                    table(
                        ["Family", "Default target"],
                        [
                            ("point", link("PointCloud")),
                            (
                                "mesh",
                                "VolumeMesh for structured grids, LineMesh for drawings and NURBS curves, otherwise TriangleMesh.",
                            ),
                            ("cad", link("BRep")),
                            (
                                "grid",
                                "SparseGrid for sparse fields or anisotropic sampled fields, otherwise VoxelGrid.",
                            ),
                            (
                                "field",
                                "SparseField for SparseGrid, otherwise SampledField.",
                            ),
                        ],
                    ),
                ]
            )
    else:
        path = Path(inspect.getfile(obj)).relative_to(ROOT).as_posix()
        parts.append(f"[View source ↗]({REPO}{path}#L{inspect.getsourcelines(obj)[1]})")
        if not inspect.isabstract(obj):
            sig = declaration(name, obj)
            parts.append(block(sig))
            if "<factory>" in sig:
                parts.append(
                    "`<factory>` creates a fresh value for each instance. The table shows its initial value."
                )
            parts.extend(
                [
                    "## Parameters",
                    table(["Name", "Default", "Description"], parameters(name, obj)),
                ]
            )
        if inspect.isclass(obj):
            parts.extend(class_info(obj))
        else:
            parts.extend(["## Returns", RETURNS[name]])
        if not inspect.isabstract(obj):
            parts.extend(["## Raises", ERRORS[name]])
    parts.extend(["## Examples", block(example(name))])
    if inspect.isclass(obj):
        parts.extend(operations(obj))
    related = [n for n in GROUPS[group] if n != name]
    if group == "Adapters":
        related = [n for n in related if n.split("_")[1] == name.split("_")[1]]
    parts.extend(
        ["## See also", " · ".join([*map(link, related), "[API index](/api)"])]
    )
    return "\n\n".join(parts) + "\n"


def generate():
    names = [n for group in GROUPS.values() for n in group]
    if sorted(names) != sorted(g.__all__):
        raise ValueError(
            f"Check API groups for duplicates or changed exports: {set(names) ^ set(g.__all__)}"
        )
    marker = "<!-- Generated by reference.py -->"
    out = DOCS / "api"
    out.mkdir(exist_ok=True)
    index = []
    sidebar = [{"text": "Overview", "link": "/api"}]
    for title, members in GROUPS.items():
        index.extend(
            [
                "## " + title,
                table(["Member", "Purpose"], [(link(n), SUMMARY[n]) for n in members]),
            ]
        )
        items = []
        for n in members:
            (out / f"{n}.md").write_text(
                page(n, title) + "\n" + marker + "\n", encoding="utf8"
            )
            items.append({"text": n, "link": f"/api/{n}"})
        sidebar.append(
            {"text": title, "items": items, "collapsed": title != "Core functions"}
        )
    for old in out.glob("*.md"):
        if (
            old.stem not in names
            and old.is_file()
            and not old.is_symlink()
            and old.read_text(encoding="utf8").rstrip().endswith(marker)
        ):
            old.unlink()
    config = DOCS / ".vitepress"
    (config / "api-index.md").write_text("\n\n".join(index) + "\n", encoding="utf8")
    (config / "api-sidebar.json").write_text(json.dumps(sidebar), encoding="utf8")
    print(f"Generated {len(names)} API pages")


if __name__ == "__main__":
    generate()
