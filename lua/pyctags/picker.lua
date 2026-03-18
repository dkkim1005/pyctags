local M = {}

local ns = vim.api.nvim_create_namespace("pyctags_picker")

-- Link highlight group (once)
vim.api.nvim_set_hl(0, "PycTagsPickerSel", { link = "Visual", default = true })

---@param count integer
---@return { width: integer, height: integer, row: integer, col: integer }
local function compute_layout(count)
  local editor_w = vim.o.columns
  local editor_h = vim.o.lines - vim.o.cmdheight - 1
  local width = math.min(math.floor(editor_w * 0.8), math.max(60, editor_w - 10))
  local height = math.min(math.floor(editor_h * 0.7), count)
  height = math.max(height, 1)
  local row = math.floor((editor_h - height) / 2)
  local col = math.floor((editor_w - width) / 2)
  return { width = width, height = height, row = row, col = col }
end

---@param entries table[]
---@param opts { format: fun(entry: table): string, on_select: fun(entry: table) }
function M.open(entries, opts)
  if not entries or #entries == 0 then
    return
  end

  -- Single entry: skip window, select directly
  if #entries == 1 then
    local ok, err = pcall(opts.on_select, entries[1])
    if not ok then
      vim.notify("pyctags: select callback error: " .. tostring(err), vim.log.levels.ERROR)
    end
    return
  end

  local lines = {}
  for i, e in ipairs(entries) do
    lines[i] = opts.format(e)
  end

  local layout = compute_layout(#lines)

  -- Create scratch buffer
  local buf = vim.api.nvim_create_buf(false, true)
  vim.bo[buf].buftype = "nofile"
  vim.bo[buf].bufhidden = "wipe"
  vim.bo[buf].modifiable = true
  vim.api.nvim_buf_set_lines(buf, 0, -1, false, lines)
  vim.bo[buf].modifiable = false

  -- Open floating window
  local win = vim.api.nvim_open_win(buf, true, {
    relative = "editor",
    width = layout.width,
    height = layout.height,
    row = layout.row,
    col = layout.col,
    border = "rounded",
    style = "minimal",
  })

  local cursor = 1

  local function update_highlight()
    vim.api.nvim_buf_clear_namespace(buf, ns, 0, -1)
    vim.api.nvim_buf_add_highlight(buf, ns, "PycTagsPickerSel", cursor - 1, 0, -1)
  end

  local function close()
    if vim.api.nvim_win_is_valid(win) then
      vim.api.nvim_win_close(win, true)
    end
  end

  local function select()
    local entry = entries[cursor]
    close()
    local ok, err = pcall(opts.on_select, entry)
    if not ok then
      vim.notify("pyctags: select callback error: " .. tostring(err), vim.log.levels.ERROR)
    end
  end

  local function move(delta)
    cursor = math.max(1, math.min(#entries, cursor + delta))
    vim.api.nvim_win_set_cursor(win, { cursor, 0 })
    update_highlight()
  end

  -- Initial highlight
  update_highlight()

  -- Keymaps
  local map_opts = { buffer = buf, nowait = true, silent = true }
  vim.keymap.set("n", "j", function() move(1) end, map_opts)
  vim.keymap.set("n", "k", function() move(-1) end, map_opts)
  vim.keymap.set("n", "<Down>", function() move(1) end, map_opts)
  vim.keymap.set("n", "<Up>", function() move(-1) end, map_opts)
  vim.keymap.set("n", "<CR>", select, map_opts)
  vim.keymap.set("n", "<Esc>", close, map_opts)
  vim.keymap.set("n", "q", close, map_opts)

  -- Auto-close on leave
  vim.api.nvim_create_autocmd("WinLeave", {
    buffer = buf,
    once = true,
    callback = close,
  })
end

return M
