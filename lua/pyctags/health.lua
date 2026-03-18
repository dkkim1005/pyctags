local M = {}

M.check = function()
  vim.health.start("pyctags")

  local pyctags = require("pyctags")

  -- Report user config
  if pyctags.config.python then
    vim.health.info("User configured python: " .. pyctags.config.python)
  else
    vim.health.info("No explicit python configured (will auto-detect)")
  end

  -- Check bundled venv
  local pdir = pyctags.plugin_dir()
  local venv_python = pdir .. "/.venv/bin/python"

  if vim.fn.executable(venv_python) == 1 then
    vim.health.ok("Bundled venv found: " .. venv_python)
  else
    vim.health.warn("No bundled venv at " .. pdir .. "/.venv",
      { "Run :PycTagsInstall or bash " .. pdir .. "/install.sh" })
  end

  -- Validate configured python if set
  if pyctags.config.python then
    local result = vim.system(
      { pyctags.config.python, "-c", "import pyctags" },
      { text = true }
    ):wait()
    if result.code == 0 then
      vim.health.ok("Configured python can import pyctags")
    else
      vim.health.warn("Configured python '" .. pyctags.config.python
        .. "' cannot import pyctags (will fall back to bundled venv)")
    end
  end

  -- Resolve python (fresh, no cache)
  pyctags.reset_python_cache()
  local python = pyctags.resolve_python()
  vim.health.info("Resolved python: " .. python)

  -- Check if pyctags module is importable with resolved python
  local result = vim.system(
    { python, "-c", "import pyctags; print(pyctags.__file__)" },
    { text = true }
  ):wait()

  if result.code == 0 then
    vim.health.ok("pyctags module found: " .. vim.trim(result.stdout))
  else
    vim.health.error("pyctags module not importable with " .. python,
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
