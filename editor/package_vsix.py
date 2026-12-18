"""Build the NOVA VS Code extension into a .vsix file, without Node or vsce.

A .vsix is a zip archive holding [Content_Types].xml, extension.vsixmanifest
and the extension's files under extension/. This script writes exactly that.

    python3 editor/package_vsix.py            # writes editor/nova-lang-<version>.vsix
    python3 editor/package_vsix.py --out x.vsix
"""

import argparse
import json
import pathlib
import sys
import zipfile
from xml.sax.saxutils import escape

HERE = pathlib.Path(__file__).resolve().parent
EXT = HERE / "vscode-extension"

# Files that go into the package, relative to vscode-extension/.
FILES = [
    "package.json",
    "extension.js",
    "language-configuration.json",
    "syntaxes/nova.tmLanguage.json",
    "snippets/nova.json",
    "README.md",
    "LICENSE.txt",
    "icon.png",
    "media/nova-activity.svg",
    "media/nova-file.svg",
]

CONTENT_TYPES = {
    ".json": "application/json",
    ".js": "application/javascript",
    ".md": "text/markdown",
    ".txt": "text/plain",
    ".png": "image/png",
    ".svg": "image/svg+xml",
    ".vsixmanifest": "text/xml",
}


def manifest(pkg):
    attr = lambda s: escape(str(s), {'"': "&quot;"})  # noqa: E731
    repo = pkg.get("repository", {}).get("url", "")
    props = [
        ("Microsoft.VisualStudio.Code.Engine", pkg["engines"]["vscode"]),
        ("Microsoft.VisualStudio.Code.ExtensionDependencies", ""),
        ("Microsoft.VisualStudio.Code.ExtensionPack", ""),
        ("Microsoft.VisualStudio.Code.ExtensionKind", "workspace"),
        ("Microsoft.VisualStudio.Services.Links.Source", repo),
        ("Microsoft.VisualStudio.Services.Links.GitHub", repo),
        ("Microsoft.VisualStudio.Services.Links.Support", pkg.get("bugs", {}).get("url", "")),
        ("Microsoft.VisualStudio.Services.Links.Learn", pkg.get("homepage", "")),
        ("Microsoft.VisualStudio.Services.GitHubFlavoredMarkdown", "true"),
        ("Microsoft.VisualStudio.Services.Content.Pricing", "Free"),
    ]
    props_xml = "\n      ".join(f'<Property Id="{k}" Value="{attr(v)}" />' for k, v in props)
    return f"""<?xml version="1.0" encoding="utf-8"?>
<PackageManifest Version="2.0.0" xmlns="http://schemas.microsoft.com/developer/vsx-schema/2011" xmlns:d="http://schemas.microsoft.com/developer/vsx-schema-design/2011">
  <Metadata>
    <Identity Language="en-US" Id="{attr(pkg['name'])}" Version="{attr(pkg['version'])}" Publisher="{attr(pkg['publisher'])}" />
    <DisplayName>{escape(pkg['displayName'])}</DisplayName>
    <Description xml:space="preserve">{escape(pkg['description'])}</Description>
    <Tags>{escape(','.join(pkg.get('keywords', []) + ['nova']))}</Tags>
    <Categories>{escape(','.join(pkg['categories']))}</Categories>
    <GalleryFlags>Public</GalleryFlags>
    <Properties>
      {props_xml}
    </Properties>
    <License>extension/LICENSE.txt</License>
    <Icon>extension/icon.png</Icon>
  </Metadata>
  <Installation>
    <InstallationTarget Id="Microsoft.VisualStudio.Code" />
  </Installation>
  <Dependencies />
  <Assets>
    <Asset Type="Microsoft.VisualStudio.Code.Manifest" Path="extension/package.json" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Content.Details" Path="extension/README.md" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Content.License" Path="extension/LICENSE.txt" Addressable="true" />
    <Asset Type="Microsoft.VisualStudio.Services.Icons.Default" Path="extension/icon.png" Addressable="true" />
  </Assets>
</PackageManifest>
"""


def content_types(names):
    exts = sorted({pathlib.PurePosixPath(n).suffix for n in names} | {".vsixmanifest"})
    defaults = "".join(f'<Default Extension="{e}" ContentType="{CONTENT_TYPES[e]}" />' for e in exts)
    return ('<?xml version="1.0" encoding="utf-8"?>\n'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            f"{defaults}</Types>\n")


def build(out=None):
    pkg = json.loads((EXT / "package.json").read_text(encoding="utf-8"))
    missing = [f for f in FILES if not (EXT / f).is_file()]
    if missing:
        raise SystemExit(f"package_vsix: missing files: {', '.join(missing)}")
    for ref in (pkg.get("icon"), pkg.get("main")):
        if ref and ref.lstrip("./") not in FILES:
            raise SystemExit(f"package_vsix: package.json refers to {ref}, which is not packaged")
    out = pathlib.Path(out) if out else HERE / f"{pkg['name']}-{pkg['version']}.vsix"
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types(FILES))
        z.writestr("extension.vsixmanifest", manifest(pkg))
        for f in FILES:
            z.write(EXT / f, f"extension/{f}")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", help="where to write the .vsix")
    args = ap.parse_args(argv)
    out = build(args.out)
    print(f"wrote {out.name} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    sys.exit(main())
