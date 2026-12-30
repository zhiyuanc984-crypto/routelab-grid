"""Read the official Moving AI maps straight from the downloaded archives."""
from functools import lru_cache
import hashlib
import pathlib
import zipfile

FREE = b".GS"                      # plain ground and swamp are free, trees, water and out of bounds are not
WALL = bytes(0 if c in FREE else 1 for c in range(256))
KINDS = {"rooms": ("room",), "mazes": ("maze",), "games": ("dao", "bg512", "wc3maps512"), "streets": ("street",)}
SHA256 = {
    "room-map.zip": "f1442dea9b6f8d828e393ea4db90a12d3d87e535c278aa392a6008e3026d5c86",
    "room-scen.zip": "ad0dc899eb3e78cf0af1569be4e3bde8f4c6d91f00bef8736ade11c2b97c0c61",
    "maze-map.zip": "c89a11188104953a79bd5ab5020f82f3749cdff3bd2ba04efa7d9c62fe1eefb2",
    "maze-scen.zip": "b6123a77a45e6d7ad1f8a12bd675d1b551365fac0d837fb31cea15d388b40a67",
    "dao-map.zip": "229393af31caaec732e5f4fd923940845ab056e94dadfb96b8afc24da472d3af",
    "dao-scen.zip": "7a0072450ff4c04fd4cf2c5e4651b11bfa4078582ecdcee95784e5196abf69ef",
    "bg512-map.zip": "babe4274380df5a757913ed520b988375a80879aefb43acc875caa2b32d1ed71",
    "bg512-scen.zip": "13382dbebe28839c437c33a2c411d7ded9089821a92971d1545e0f7674a891a2",
    "wc3maps512-map.zip": "12ef51dea736c0dedfd4fc0a04234751af27c7247cb4ae53e9d0ff467976c17a",
    "wc3maps512-scen.zip": "cd4c41ea8cfe9d6bb8a560271a0f6f1a120828b4420514c8543ec636f07c3788",
    "street-map.zip": "588442dee46ae99c4194831baafca2b121fe0b037de7a4c57f142e4fa55e1da8",
    "street-scen.zip": "fed6a54c370a4041e07ec94f02aca9416d5149037151418f2908ebae28b4b6d2"}


class Maps:
    def __init__(self, folder):
        self.folder = pathlib.Path(folder)
        self.archive = lru_cache(None)(self._archive)

    def _archive(self, name):
        path = self.folder / name
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest() != SHA256[name]:
            raise ValueError(f"{path} is not the official file")
        z = zipfile.ZipFile(path)
        return z, {pathlib.PurePosixPath(n).name: n for n in z.namelist() if not n.endswith("/")}

    def text(self, archive, name):
        z, names = self.archive(archive)
        return z.read(names[name]).decode("ascii").splitlines()

    def names(self, kind):
        return [(a, n) for a in KINDS[kind] for n in sorted(self.archive(f"{a}-map.zip")[1]) if n.endswith(".map")]

    def load(self, family, name):
        """(walls, width, height). walls holds one byte per cell, 1 for a wall."""
        lines = self.text(f"{family}-map.zip", name)
        height, width = int(lines[1].split()[1]), int(lines[2].split()[1])
        body = "".join(lines[4:4 + height]).encode("ascii")
        if len(body) != width * height:
            raise ValueError(f"{name} has the wrong size")
        return body.translate(WALL), width, height

    def pairs(self, family, name, width):
        """Official start and goal of every scenario row, as cell indices, with the official length."""
        rows = [t.split() for t in self.text(f"{family}-scen.zip", name + ".scen")[1:] if t.strip()]
        return [(int(r[5]) * width + int(r[4]), int(r[7]) * width + int(r[6]), float(r[8])) for r in rows]
