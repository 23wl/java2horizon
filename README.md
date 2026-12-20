# java2horizon

Convert a Minecraft Java mod (Forge/Fabric/NeoForge/Quilt jar) into a Horizon `.hmod` content mod.

Horizon is a Rust rewrite of Minecraft and does not run Java mods. What carries over from a Java mod is its data and assets (blocks, items, recipes, loot, tags, models, textures, world generation). This tool extracts those and repackages them as a Horizon content mod (`.hmod`). Java code (`.class`) is **not** converted; mods with behavior need a manual native Rust port.

## Install

Requires Python 3.8+ (no dependencies).

```bash
git clone https://github.com/23wl/java2horizon.git
cd java2horizon
```

## Usage

```bash
python java2horizon.py path/to/mod.jar
python java2horizon.py path/to/mod.jar -o out.hmod
python java2horizon.py path/to/extracted/mod/dir
python java2horizon.py mod.jar --id my_mod
```

## What it does

- Reads `fabric.mod.json`, `META-INF/mods.toml`, or `mcmod.info` for mod metadata.
- Extracts `assets/` and `data/` into a `.hmod` (flat zip layout).
- Generates a valid `horizon-mod.toml` manifest (`api = "0.2"`).
- Warns when Java code is present (not converted).
- Renames asset/data namespaces to match the Horizon mod id.

## Limitations

- Only content (data + assets) is converted. Code mods are not auto-ported.
- Horizon targets Minecraft 26.3; older content may need adjustments.
- Mod dependencies are not mapped (Horizon uses its own dependency format).

## License

MIT
