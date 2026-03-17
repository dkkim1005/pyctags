local M = {}

M.check = function()
  vim.health.start("pyctags")

  -- Check bundled venv
  local source = debug.getinfo(1, "S").source:sub(2)
  local pdir = vim.fn.fnamemodify(source, ":h:h:h")
  local venv_python = pdir .. "/.venv/bin/python"

  if vim.fn.executable(venv_python) == 1 then
    vim.health.ok("Bundled venv found: " .. venv_python)
  else
    vim.health.warn("No bundled venv at " .. pdir .. "/.venv",
      { "Run :PycTagsInstall or bash " .. pdir .. "/install.sh" })
  end

  -- Check if pyctags module is importable
  local python = require("pyctags").config.python
    or (vim.fn.executable(venv_python) == 1 and venv_python)
    or "python3"
  local result = vim.system(
    { python, "-c", "import pyctags; print(pyctags.__file__)" },
    { text = true }
  ):wait()

  if result.code == 0 then
    vim.health.ok("pyctags module found: " .. vim.trim(result.stdout))
  else
    vim.health.error("pyctags module not importable",
      { "Run :PycTagsInstall or pip install pyctags" })
  end

  -- Check Python version
  local ver_result = vim.system(
    { python, "-c", "import sys; v=sys.version_info; print(f'{v.major}.{v.minor}.{v.micro}')" },
    { text = true }
  ):wait()

  if ver_result.code == 0 then
    vim.health.ok("Python: " .. vim.trim(ver_result.stdout))
  end
end

return M
