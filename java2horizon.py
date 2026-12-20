#!/usr/bin/env python3
"""Convert a Minecraft Java mod (jar) into a Horizon .hmod content mod."""

import argparse
import io
import json
import os
import re
import sys
import zipfile


def sanitize_id(raw):
    raw = (raw or "").strip().lower()
    raw = re.sub(r"[^a-z0-9_]", "_", raw)
    raw = re.sub(r"_+", "_", raw).strip("_")
    if not raw:
        raw = "mod"
    if not raw[0].isalpha():
        raw = "m_" + raw
    return raw[:64]


def parse_fabric(data):
    info = json.loads(data)
    authors = info.get("authors", [])
    if isinstance(authors, list):
        authors = [a if isinstance(a, str) else a.get("name", "") for a in authors]
    elif isinstance(authors, dict):
        authors = list(authors.keys())
    else:
        authors = [str(authors)]
    return {
        "id": info.get("id", ""),
        "name": info.get("name", ""),
        "version": info.get("version", "1.0.0"),
        "description": info.get("description", ""),
        "authors": [a for a in authors if a],
        "icon": info.get("icon", ""),
    }


def parse_forge_toml(text):
    # Very small TOMS-like parser for mods.toml
    info = {"id": "", "name": "", "version": "1.0.0", "description": "", "authors": [], "icon": ""}
    # modId
    m = re.search(r'modId\s*=\s*"([^"]*)"', text)
    if m:
        info["id"] = m.group(1)
    m = re.search(r'displayName\s*=\s*"([^"]*)"', text)
    if m:
        info["name"] = m.group(1)
    m = re.search(r'description\s*=\s*"([^"]*)"', text, re.S)
    if m:
        info["description"] = m.group(1)
    m = re.search(r'authors\s*=\s*"([^"]*)"', text)
    if m:
        info["authors"] = [a.strip() for a in m.group(1).split(",") if a.strip()]
    m = re.search(r'version\s*=\s*"([^"]*)"', text)
    if m:
        info["version"] = m.group(1)
    m = re.search(r'logoFile\s*=\s*"([^"]*)"', text)
    if m:
        info["icon"] = m.group(1)
    return info


def parse_mcmod_info(data):
    try:
        arr = json.loads(data)
    except Exception:
        return None
    if not isinstance(arr, list) or not arr:
        return None
    e = arr[0]
    return {
        "id": e.get("modid", ""),
        "name": e.get("name", ""),
        "version": e.get("version", "1.0.0"),
        "description": e.get("description", ""),
        "authors": e.get("authorList", []) or [],
        "icon": e.get("logoFile", ""),
    }


def detect_mod_info(zf):
    # Fabric / Quilt
    for cand in ("fabric.mod.json", "quilt.mod.json"):
        if cand in zf.namelist():
            try:
                return parse_fabric(zf.read(cand))
            except Exception:
                pass
    # Forge / NeoForge
    if "META-INF/mods.toml" in zf.namelist():
        try:
            text = zf.read("META-INF/mods.toml").decode("utf-8", "replace")
            return parse_forge_toml(text)
        except Exception:
            pass
    # Older forge
    if "mcmod.info" in zf.namelist():
        try:
            return parse_mcmod_info(zf.read("mcmod.info"))
        except Exception:
            pass
    return None


def collect_entries(zf):
    assets = []
    data = []
    code = False
    other = []
    for info in zf.infolist():
        name = info.filename
        if name.endswith("/"):
            continue
        low = name.lower()
        if low.startswith("assets/"):
            assets.append(info)
        elif low.startswith("data/"):
            data.append(info)
        elif low.endswith(".class"):
            code = True
        else:
            other.append(info)
    return assets, data, code, other


def rewrite_path(path, old_ns, new_id):
    parts = path.split("/")
    if len(parts) >= 2 and parts[0] in ("assets", "data") and parts[1] == old_ns:
        parts[1] = new_id
        return "/".join(parts)
    return path


def build_manifest(info, has_code, has_content):
    mod_id = sanitize_id(info.get("id") or "mod")
    name = info.get("name") or mod_id
    version = info.get("version") or "1.0.0"
    # normalize version: ensure at least x.y.z
    if version.count(".") == 0:
        version = version + ".0.0"
    elif version.count(".") == 1:
        version = version + ".0"
    description = (info.get("description") or "").replace("\n", " ").strip()
    if not description:
        description = "Converted from a Minecraft Java mod."
    authors = info.get("authors") or ["Unknown"]
    lines = []
    lines.append('id = "%s"' % mod_id)
    lines.append('name = "%s"' % name.replace('"', '\\"'))
    lines.append('version = "%s"' % version)
    lines.append('description = "%s"' % description.replace('"', '\\"'))
    lines.append("authors = [%s]" % ", ".join('"%s"' % a.replace('"', '\\"') for a in authors))
    lines.append('license = "MIT"')
    lines.append('api = "0.2"')
    lines.append('side = "both"')
    lines.append('capabilities = ["registries"]')
    lines.append("")
    return mod_id, "\n".join(lines)


def convert(inp_path, out_path, id_override=None):
    if os.path.isdir(inp_path):
        # build a zip in memory from directory
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, _, files in os.walk(inp_path):
                for fn in files:
                    full = os.path.join(root, fn)
                    arc = os.path.relpath(full, inp_path).replace(os.sep, "/")
                    zf.write(full, arc)
        buf.seek(0)
        zf = zipfile.ZipFile(buf)
        close_zf = True
    else:
        zf = zipfile.ZipFile(inp_path)
        close_zf = True

    info = detect_mod_info(zf) or {}
    if id_override:
        info["id"] = id_override

    assets, data, has_code, other = collect_entries(zf)

    # Determine old namespace from first asset/data entry
    old_ns = None
    for e in assets + data:
        parts = e.filename.split("/")
        if len(parts) >= 2:
            old_ns = parts[1]
            break
    if not old_ns:
        old_ns = info.get("id") or "mod"

    mod_id, manifest = build_manifest(info, has_code, bool(assets or data))
    if id_override:
        # rebuild manifest id already uses override via info; fine
        pass

    # icon
    icon_entry = None
    icon_path = info.get("icon", "")
    if icon_path and icon_path in zf.namelist():
        icon_entry = icon_path
    # common fallbacks
    if icon_entry is None:
        for cand in ("pack.png", "icon.png", "logo.png"):
            if cand in zf.namelist():
                icon_entry = cand
                break

    out_buf = io.BytesIO()
    with zipfile.ZipFile(out_buf, "w", zipfile.ZIP_DEFLATED) as out:
        out.writestr("horizon-mod.toml", manifest)
        # assets + data with namespace rewrite
        for e in assets + data:
            new_path = rewrite_path(e.filename, old_ns, mod_id)
            out.writestr(new_path, zf.read(e.filename))
        # icon
        if icon_entry:
            out.writestr("icon.png", zf.read(icon_entry))
        # include pack.mcmeta? skip

    if close_zf:
        zf.close()

    with open(out_path, "wb") as f:
        f.write(out_buf.getvalue())

    # report
    print("Converted mod: %s" % (info.get("name") or mod_id))
    print("Horizon id: %s" % mod_id)
    print("Version: %s" % (info.get("version") or "1.0.0"))
    print("Assets: %d, Data: %d" % (len(assets), len(data)))
    if has_code:
        print("WARNING: Java code (.class) detected. Code is NOT converted; only content (assets/data) is carried over. Native behavior requires a manual Rust port.")
    if not assets and not data:
        print("WARNING: No assets/ or data/ found. The output is a stub manifest only.")
    print("Output: %s" % out_path)


def main():
    parser = argparse.ArgumentParser(description="Convert a Minecraft Java mod into a Horizon .hmod content mod.")
    parser.add_argument("input", help="Path to a .jar or extracted mod directory")
    parser.add_argument("-o", "--output", help="Output .hmod path (default: <id>.hmod)")
    parser.add_argument("--id", help="Override the Horizon mod id")
    args = parser.parse_args()

    info_preview = {}
    try:
        if not os.path.isdir(args.input):
            with zipfile.ZipFile(args.input) as zf:
                info_preview = detect_mod_info(zf) or {}
    except Exception:
        info_preview = {}

    base_id = args.id or info_preview.get("id") or os.path.splitext(os.path.basename(args.input))[0]
    mod_id = sanitize_id(base_id)
    out_path = args.output or (mod_id + ".hmod")
    convert(args.input, out_path, args.id)


if __name__ == "__main__":
    main()
