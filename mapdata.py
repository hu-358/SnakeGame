import json
import os

from settings import MAPS_DIR


class MapManager:
    def __init__(self):
        self.maps_dir = MAPS_DIR
        os.makedirs(self.maps_dir, exist_ok=True)

    def list_maps(self):
        """返回 [{name, size, grid_w, grid_h, filename}, ...]"""
        maps = []
        if not os.path.exists(self.maps_dir):
            return maps
        for filename in os.listdir(self.maps_dir):
            if not filename.endswith(".json"):
                continue
            filepath = os.path.join(self.maps_dir, filename)
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                maps.append({
                    "name": data["name"],
                    "size": data["size"],
                    "grid_w": data["grid_w"],
                    "grid_h": data["grid_h"],
                    "filename": filename,
                })
            except (json.JSONDecodeError, KeyError, IOError):
                pass
        return maps

    def load_map(self, map_name):
        """加载指定名称的地图，返回完整 data 或 None"""
        for m in self.list_maps():
            if m["name"] == map_name:
                filepath = os.path.join(self.maps_dir, m["filename"])
                try:
                    with open(filepath, "r", encoding="utf-8") as f:
                        return json.load(f)
                except (json.JSONDecodeError, IOError):
                    return None
        return None

    def save_map(self, name, size, grid_w, grid_h, walls):
        """保存新地图；同名时返回 False"""
        existing = self.list_maps()
        if any(m["name"] == name for m in existing):
            return False

        safe = "".join(
            c for c in name if c.isalnum() or c in ("_", "-", " ")
        ).strip().replace(" ", "_") or "unnamed"
        filepath = os.path.join(self.maps_dir, f"{safe}.json")

        data = {
            "name": name,
            "size": size,
            "grid_w": grid_w,
            "grid_h": grid_h,
            "walls": list(walls),
        }
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False)
        return True

    def delete_map(self, map_name):
        for m in self.list_maps():
            if m["name"] == map_name:
                os.remove(os.path.join(self.maps_dir, m["filename"]))
                return True
        return False
