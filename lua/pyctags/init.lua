local M = {}

M.config = {
  python = nil, -- auto-detected; set explicitly to override
}

local _resolved_python = nil

--- Resolve the plugin directory (where install.sh and .venv live).
---@return string
function M.plugin_dir()
  local source = debug.getinfo(1, "S").source:sub(2) -- strip leading "@"
  -- source is <plugin>/lua/pyctags/init.lua → go up 3 levels
  return vim.fn.fnamemodify(source, ":h:h:h")
end

--- Check whether a given python executable can import pyctags.
---@param python_path string
---@return boolean
local function can_import_pyctags(python_path)
  local result = vim.system(
    { python_path, "-c", "import pyctags" },
    { text = true }
  ):wait()
  return result.code == 0
end

--- Find the Python executable, validating that it can import pyctags.
--- Falls back to the bundled venv when the configured python cannot.
---@return string?
function M.resolve_python()
  if _resolved_python then
    return _resolved_python
  end

  -- Try user-configured python first
  if M.config.python then
    if can_import_pyctags(M.config.python) then
      _resolved_python = M.config.python
      return _resolved_python
    end
    vim.notify(
      "pyctags: configured python '" .. M.config.python
        .. "' falling back to bundled venv",
      vim.log.levels.INFO
    )
  end

  -- Try bundled venv
  local venv_python = M.plugin_dir() .. "/.venv/bin/python"
  if vim.fn.executable(venv_python) == 1 and can_import_pyctags(venv_python) then
    _resolved_python = venv_python
    return _resolved_python
  end

  -- Last resort: system python3 (don't re-cache M.config.python — it already failed validation)
  vim.notify("pyctags: no working python found, falling back to 'python3'", vim.log.levels.WARN)
  _resolved_python = "python3"
  return _resolved_python
end

--- Clear the cached resolved python (useful for health check re-evaluation).
function M.reset_python_cache()
  _resolved_python = nil
end

--- Run a pyctags CLI command and return decoded JSON or nil + error.
---@param args string[]
---@return any|nil, string|nil
local function run_pyctags(args)
  local python = M.resolve_python()
  local cmd = { python, "-m", "pyctags" }
  for _, a in ipairs(args) do
    cmd[#cmd + 1] = a
  end

  local result = vim.system(cmd, { text = true }):wait()
  if result.code ~= 0 then
    return nil, result.stderr or "pyctags command failed"
  end

  local ok, decoded = pcall(vim.json.decode, result.stdout)
  if not ok then
    return nil, "failed to decode JSON"
  end
  return decoded, nil
end

--- tagfunc implementation for seamless Ctrl-], g], Ctrl-t
---@param pattern string
---@param flags string
---@param _info table
---@return table|nil
function M.tagfunc(pattern, flags, _info)
  -- Fall back to default for regex patterns
  if flags:find("r") then
    return nil
  end

  local results, err = run_pyctags({ "lookup", pattern, "--json" })
  if err or not results or #results == 0 then
    return nil
  end

  return results
end

--- Index the current project
function M.index()
  vim.notify("pyctags: indexing...", vim.log.levels.INFO)
  vim.system({ M.resolve_python(), "-m", "pyctags", "index" }, { text = true }, function(result)
    vim.schedule(function()
      if result.code ~= 0 then
        vim.notify("pyctags: indexing failed: " .. (result.stderr or ""), vim.log.levels.ERROR)
      else
        vim.notify("pyctags: indexing complete", vim.log.levels.INFO)
      end
    end)
  end)
end

--- Populate quickfix with callers of a function
---@param name string
function M.callers(name)
  local results, err = run_pyctags({ "callers", name, "--json" })
  if err then
    vim.notify("pyctags: " .. err, vim.log.levels.ERROR)
    return
  end
  if not results or #results == 0 then
    vim.notify("pyctags: no callers found for " .. name, vim.log.levels.INFO)
    return
  end
  require("pyctags.picker").open(results, {
    format = function(e)
      return string.format("%s:%d  %s", vim.fn.fnamemodify(e.filename, ":~:."), e.lnum, e.text)
    end,
    on_select = function(e)
      vim.cmd("edit " .. vim.fn.fnameescape(e.filename))
      vim.api.nvim_win_set_cursor(0, { e.lnum, 0 })
    end,
  })
end

--- Populate quickfix with files including a header
---@param header string
function M.includers(header)
  local results, err = run_pyctags({ "includers", header, "--json" })
  if err then
    vim.notify("pyctags: " .. err, vim.log.levels.ERROR)
    return
  end
  if not results or #results == 0 then
    vim.notify("pyctags: no files include " .. header, vim.log.levels.INFO)
    return
  end
  require("pyctags.picker").open(results, {
    format = function(e)
      return string.format("%s:%d  %s", vim.fn.fnamemodify(e.filename, ":~:."), e.lnum, e.text)
    end,
    on_select = function(e)
      vim.cmd("edit " .. vim.fn.fnameescape(e.filename))
      vim.api.nvim_win_set_cursor(0, { e.lnum, 0 })
    end,
  })
end

--- Resolve a symbol to its type definition and jump there
---@param name string
---@param file string
function M.resolve(name, file)
  local results, err = run_pyctags({ "resolve", name, "--file", file, "--json" })
  if err then
    vim.notify("pyctags: " .. err, vim.log.levels.ERROR)
    return
  end
  if not results or #results == 0 then
    vim.notify("pyctags: no type definition found for " .. name, vim.log.levels.INFO)
    return
  end

  require("pyctags.picker").open(results, {
    format = function(e)
      return string.format("[%s] %s  %s:%s", e.kind, e.name, vim.fn.fnamemodify(e.filename, ":~:."), e.cmd)
    end,
    on_select = function(e)
      vim.cmd("edit " .. vim.fn.fnameescape(e.filename))
      vim.cmd(e.cmd)
    end,
  })
end

--- List symbols in a file, displayed in a scratch buffer
---@param file string
function M.symbols(file)
  local results, err = run_pyctags({ "symbols", file, "--json" })
  if err then
    vim.notify("pyctags: " .. err, vim.log.levels.ERROR)
    return
  end
  if not results or #results == 0 then
    vim.notify("pyctags: no symbols found in " .. file, vim.log.levels.INFO)
    return
  end

  require("pyctags.picker").open(results, {
    format = function(e)
      local scope = (e.scope and e.scope ~= vim.NIL) and (" [" .. e.scope .. "]") or ""
      return string.format("%5d  %-10s  %s%s", e.line, e.kind, e.name, scope)
    end,
    on_select = function(e)
      vim.api.nvim_win_set_cursor(0, { e.line, 0 })
    end,
  })
end

--- Push current position onto the tag stack, then jump
---@param word string
---@param entry table  { filename, cmd }
local function tag_jump(word, entry)
  local from = { vim.fn.bufnr("%"), vim.fn.line("."), vim.fn.col("."), 0 }
  local winid = vim.fn.win_getid()
  vim.fn.settagstack(winid, { items = { { tagname = word, from = from } } }, "a")
  vim.cmd("edit " .. vim.fn.fnameescape(entry.filename))
  vim.cmd(entry.cmd)
end

--- Jump to a header file by include path
---@param header string
function M.jump_to_header(header)
  local results, err = run_pyctags({ "find-header", header, "--json" })
  if err or not results or #results == 0 then
    vim.notify("pyctags: header not found: " .. header, vim.log.levels.WARN)
    return
  end
  require("pyctags.picker").open(results, {
    format = function(e)
      return vim.fn.fnamemodify(e.filename, ":~:.")
    end,
    on_select = function(e)
      tag_jump(header, e)
    end,
  })
end

--- Jump to definition of word under cursor, using picker for multiple matches
function M.jump_to_definition()
  local line = vim.api.nvim_get_current_line()
  local header = line:match('^%s*#%s*include%s*[<"]([^>"]+)[>"]')
  if header then
    M.jump_to_header(header)
    return
  end

  local word = vim.fn.expand("<cword>")
  if word == "" then
    return
  end

  local results, err = run_pyctags({ "lookup", word, "--json" })
  if err or not results or #results == 0 then
    vim.notify("pyctags: tag not found: " .. word, vim.log.levels.WARN)
    return
  end

  require("pyctags.picker").open(results, {
    format = function(e)
      return string.format("[%s] %s  %s:%s", e.kind, e.name, vim.fn.fnamemodify(e.filename, ":~:."), e.cmd)
    end,
    on_select = function(e)
      tag_jump(word, e)
    end,
  })
end

--- Run install.sh to create/update the bundled venv
function M.install()
  local dir = M.plugin_dir()
  local script = dir .. "/install.sh"
  if vim.fn.filereadable(script) ~= 1 then
    vim.notify("pyctags: install.sh not found at " .. script, vim.log.levels.ERROR)
    return
  end
  vim.notify("pyctags: installing (this may take a moment)...", vim.log.levels.INFO)
  vim.system({ "bash", script }, { text = true }, function(result)
    vim.schedule(function()
      if result.code ~= 0 then
        vim.notify("pyctags: install failed:\n" .. (result.stderr or ""), vim.log.levels.ERROR)
      else
        vim.notify("pyctags: install complete", vim.log.levels.INFO)
      end
    end)
  end)
end

--- Plugin setup, called by user or plugin/pyctags.lua
---@param opts? table
function M.setup(opts)
  opts = opts or {}
  M.config = vim.tbl_deep_extend("force", M.config, opts)

  -- Set tagfunc
  vim.o.tagfunc = "v:lua.require'pyctags'.tagfunc"

  -- User commands
  vim.api.nvim_create_user_command("PycTagsInstall", function()
    M.install()
  end, { desc = "Install/update pyctags Python backend into bundled venv" })

  vim.api.nvim_create_user_command("PycTagsIndex", function()
    M.index()
  end, { desc = "Index/re-index the current project" })

  vim.api.nvim_create_user_command("PycTagsCallers", function(cmd)
    M.callers(cmd.args)
  end, { nargs = 1, desc = "Find callers of a function" })

  vim.api.nvim_create_user_command("PycTagsIncluders", function(cmd)
    M.includers(cmd.args)
  end, { nargs = 1, desc = "Find files including a header" })

  vim.api.nvim_create_user_command("PycTagsFindHeader", function(cmd)
    M.jump_to_header(cmd.args)
  end, { nargs = 1, desc = "Jump to a header file by include path" })

  vim.api.nvim_create_user_command("PycTagsSymbols", function(cmd)
    M.symbols(cmd.args)
  end, { nargs = 1, desc = "List symbols in a file" })

  vim.api.nvim_create_user_command("PycTagsResolve", function()
    M.resolve(vim.fn.expand("<cword>"), vim.fn.expand("%:p"))
  end, { desc = "Resolve symbol under cursor to its type definition" })

  -- Keybindings
  vim.keymap.set("n", "<C-]>", function()
    M.jump_to_definition()
  end, { desc = "pyctags: jump to definition (picker)" })

  vim.keymap.set("n", "<leader>pc", function()
    M.callers(vim.fn.expand("<cword>"))
  end, { desc = "pyctags: find callers" })

  vim.keymap.set("n", "<leader>pi", function()
    M.includers(vim.fn.expand("<cword>"))
  end, { desc = "pyctags: find includers" })

  vim.keymap.set("n", "<leader>pr", function()
    M.resolve(vim.fn.expand("<cword>"), vim.fn.expand("%:p"))
  end, { desc = "pyctags: resolve type" })
end

return M
