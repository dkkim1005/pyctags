if vim.g.loaded_pyctags then
  return
end
vim.g.loaded_pyctags = true

require("pyctags").setup()
