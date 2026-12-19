"""Exercise Watniss's shipped Lua with stand-ins for the game's registration APIs."""

import unittest
from collections import Counter
from pathlib import Path

from lupa import lua51  # type: ignore[import-untyped]

ROOT = Path(__file__).resolve().parents[1] / "watniss"

SETUP = """
GLOBAL = _G
TUNING = {GAMEMODE_STARTING_ITEMS={DEFAULT={}}, STARTING_ITEM_IMAGE_OVERRIDE={}, UNARMED_DAMAGE=10}
STRINGS = {NAMES={}, RECIPE_DESC={}, CHARACTERS={GENERIC={DESCRIBE={}}}}
PrefabFiles, TECH, recipes = {}, {NONE=0}, {}
package.loaded.containers = {params={}}
function Vector3(x,y,z) return {x=x,y=y,z=z} end
function Ingredient(name,count) return {name=name,count=count} end
function AddCharacterRecipe(name, ingredients, tech, config, filters)
    assert(not recipes[name])
    config.ingredients = ingredients
    recipes[name] = config
end
function AddPrefabPostInit() end
"""


class WatnissKit(unittest.TestCase):
    """Run the actual starting list and bow add-on, including its custom artwork."""

    def setUp(self) -> None:
        """Install the game stand-ins and read the generated mod."""
        self.lua = lua51.LuaRuntime()
        self.lua.execute(SETUP)
        self.env = self.lua.globals()
        for module in ("watniss_item_art", "watniss_bow_def"):
            source = ROOT / "scripts" / f"{module}.lua"
            self.env.package.loaded[module] = self.lua.execute(source.read_text(encoding="utf-8"))
        main = (ROOT / "modmain.lua").read_text(encoding="utf-8")
        self.lua.execute(main[main.index("TUNING.WATNISS_HEALTH") : main.index("-- Character select screen")])
        self.lua.execute(
            main[main.index("-- [dst add-on: item bow]") : main.index("-- [end add-on: item bow]")]
        )

    def test_starting_inventory(self) -> None:
        """The first spawn includes a usable kit alongside the original torch."""
        tuning = self.env.TUNING
        items = Counter(tuning.GAMEMODE_STARTING_ITEMS.DEFAULT.WATNISS.values())
        self.assertEqual(items, {"torch": 1, "watniss_bow": 1, "watniss_quiver": 1, "watniss_arrow": 20})
        for item in items.keys() - {"torch"}:
            icon = tuning.STARTING_ITEM_IMAGE_OVERRIDE[item]
            self.assertEqual(icon.image, f"{item}.tex")
            self.assertTrue((ROOT / icon.atlas).is_file())

    def test_feather_recipes(self) -> None:
        """Every feather variant produces four interchangeable arrows for the same quiver."""
        recipes = self.env.recipes
        self.assertEqual(len(list(recipes.keys())), 6)
        quiver = self.env.package.loaded.containers.params.watniss_quiver
        for feather in ("feather_crow", "feather_robin", "feather_robin_winter", "feather_canary"):
            key = "watniss_arrow" if feather == "feather_crow" else f"watniss_arrow_{feather}"
            recipe = recipes[key]
            self.assertEqual(recipe.builder_tag, "watniss")
            self.assertEqual(recipe.product, "watniss_arrow")
            self.assertEqual(recipe.numtogive, 4)
            costs = {entry.name: entry.count for entry in recipe.ingredients.values()}
            self.assertEqual(costs, {"twigs": 1, "flint": 1, feather: 1})
            self.assertTrue(quiver.itemtestfn(None, self.lua.table(prefab=recipe.product), 1))
