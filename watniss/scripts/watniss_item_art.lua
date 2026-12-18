-- Asset bindings for optional item add-ons.
return {
  bow = {
    assets = {
      { "ANIM", "anim/watniss_bow.zip" },
      { "ATLAS", "images/inventoryimages/watniss_bow.xml" },
      { "IMAGE", "images/inventoryimages/watniss_bow.tex" },
    },
    bank = "watniss_bow",
    build = "watniss_bow",
    anim = "idle",
    image = "watniss_bow",
    atlas = "images/inventoryimages/watniss_bow.xml",
    swap_build = "watniss_bow",
    swap_symbol = "swap_watniss_bow",
  },
  arrow = {
    assets = {
      { "ANIM", "anim/watniss_arrow.zip" },
      { "ATLAS", "images/inventoryimages/watniss_arrow.xml" },
      { "IMAGE", "images/inventoryimages/watniss_arrow.tex" },
    },
    bank = "watniss_arrow",
    build = "watniss_arrow",
    anim = "idle",
    image = "watniss_arrow",
    atlas = "images/inventoryimages/watniss_arrow.xml",
  },
  shot = {
    assets = {
      { "ANIM", "anim/watniss_arrow.zip" },
    },
    bank = "watniss_arrow",
    build = "watniss_arrow",
    anim = "flight",
  },
  quiver = {
    assets = {
      { "ANIM", "anim/watniss_quiver.zip" },
      { "ANIM", "anim/ui_icepack_2x3.zip" },
      { "ATLAS", "images/inventoryimages/watniss_quiver.xml" },
      { "IMAGE", "images/inventoryimages/watniss_quiver.tex" },
    },
    bank = "watniss_quiver",
    build = "watniss_quiver",
    anim = "anim",
    image = "watniss_quiver",
    atlas = "images/inventoryimages/watniss_quiver.xml",
    swap_build = "watniss_quiver",
    swap_symbol = "swap_body",
    ui_bank = "ui_icepack_2x3",
    ui_build = "ui_icepack_2x3",
  },
}
