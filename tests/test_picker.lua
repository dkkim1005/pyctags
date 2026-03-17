-- Test suite for lua/pyctags/picker.lua
-- Run with: nvim --headless -u NONE -c "set rtp+=." -l tests/test_picker.lua

local passed = 0
local failed = 0
local errors = {}

local function test(name, fn)
  local ok, err = pcall(fn)
  if ok then
    passed = passed + 1
    io.write("  PASS: " .. name .. "\n")
  else
    failed = failed + 1
    errors[#errors + 1] = { name = name, err = err }
    io.write("  FAIL: " .. name .. " -> " .. tostring(err) .. "\n")
  end
end

local function assert_eq(got, expected, msg)
  if got ~= expected then
    error(string.format("%s: expected %s, got %s", msg or "assert_eq", tostring(expected), tostring(got)))
  end
end

local function assert_true(val, msg)
  if not val then
    error(msg or "expected true")
  end
end

-- ---------------------------------------------------------------------------
-- Load the module
-- ---------------------------------------------------------------------------
local picker = require("pyctags.picker")

io.write("\n=== picker.lua tests ===\n\n")

-- ---------------------------------------------------------------------------
-- 1. Empty / nil entries → no-op
-- ---------------------------------------------------------------------------
test("open with nil entries does nothing", function()
  -- Should not error
  picker.open(nil, { format = tostring, on_select = function() end })
end)

test("open with empty table does nothing", function()
  picker.open({}, { format = tostring, on_select = function() end })
end)

-- ---------------------------------------------------------------------------
-- 2. Single entry → calls on_select directly, no window
-- ---------------------------------------------------------------------------
test("single entry calls on_select directly", function()
  local selected = nil
  picker.open({ { id = 42 } }, {
    format = function(e) return "item " .. e.id end,
    on_select = function(e) selected = e end,
  })
  assert_true(selected ~= nil, "on_select should have been called")
  assert_eq(selected.id, 42, "selected entry id")
end)

test("single entry does not create a floating window", function()
  local wins_before = #vim.api.nvim_list_wins()
  picker.open({ { id = 1 } }, {
    format = function(e) return tostring(e.id) end,
    on_select = function() end,
  })
  local wins_after = #vim.api.nvim_list_wins()
  assert_eq(wins_after, wins_before, "window count should not change")
end)

-- ---------------------------------------------------------------------------
-- 3. Multiple entries → creates a floating window with correct content
-- ---------------------------------------------------------------------------
test("multiple entries opens a floating window", function()
  local entries = { { name = "alpha" }, { name = "beta" }, { name = "gamma" } }
  local wins_before = #vim.api.nvim_list_wins()

  picker.open(entries, {
    format = function(e) return e.name end,
    on_select = function() end,
  })

  local wins_after = #vim.api.nvim_list_wins()
  assert_eq(wins_after, wins_before + 1, "should have one more window")

  -- Verify buffer content
  local buf = vim.api.nvim_get_current_buf()
  local lines = vim.api.nvim_buf_get_lines(buf, 0, -1, false)
  assert_eq(#lines, 3, "buffer should have 3 lines")
  assert_eq(lines[1], "alpha", "first line")
  assert_eq(lines[2], "beta", "second line")
  assert_eq(lines[3], "gamma", "third line")

  -- Verify buffer options
  assert_eq(vim.bo[buf].buftype, "nofile", "buftype should be nofile")
  assert_eq(vim.bo[buf].modifiable, false, "buffer should be non-modifiable")

  -- Verify it's a floating window
  local win = vim.api.nvim_get_current_win()
  local config = vim.api.nvim_win_get_config(win)
  assert_eq(config.relative, "editor", "window should be relative to editor")

  -- Clean up
  vim.api.nvim_win_close(win, true)
end)

-- ---------------------------------------------------------------------------
-- 4. Buffer-local keymaps are set
-- ---------------------------------------------------------------------------
test("buffer-local keymaps are registered", function()
  local entries = { { n = 1 }, { n = 2 }, { n = 3 } }
  picker.open(entries, {
    format = function(e) return "line " .. e.n end,
    on_select = function() end,
  })

  local buf = vim.api.nvim_get_current_buf()
  local maps = vim.api.nvim_buf_get_keymap(buf, "n")
  local bound_keys = {}
  for _, m in ipairs(maps) do
    bound_keys[m.lhs] = true
  end

  assert_true(bound_keys["j"], "j should be mapped")
  assert_true(bound_keys["k"], "k should be mapped")
  assert_true(bound_keys["<CR>"], "<CR> should be mapped")
  assert_true(bound_keys["<Esc>"], "<Esc> should be mapped")
  assert_true(bound_keys["q"], "q should be mapped")
  assert_true(bound_keys["<C-F>"] or bound_keys["<C-f>"], "<C-f> should be mapped")
  assert_true(bound_keys["<C-B>"] or bound_keys["<C-b>"], "<C-b> should be mapped")
  assert_true(bound_keys["<C-D>"] or bound_keys["<C-d>"], "<C-d> should be mapped")
  assert_true(bound_keys["<C-U>"] or bound_keys["<C-u>"], "<C-u> should be mapped")

  vim.api.nvim_win_close(0, true)
end)

-- ---------------------------------------------------------------------------
-- 5. j/k navigation moves cursor
-- ---------------------------------------------------------------------------
test("j moves cursor down", function()
  local entries = { { n = 1 }, { n = 2 }, { n = 3 }, { n = 4 } }
  picker.open(entries, {
    format = function(e) return "line " .. e.n end,
    on_select = function() end,
  })

  local win = vim.api.nvim_get_current_win()
  -- Cursor starts at line 1
  local pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 1, "initial cursor row")

  -- Simulate j
  vim.api.nvim_feedkeys("j", "x", false)
  pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 2, "cursor after j")

  vim.api.nvim_feedkeys("j", "x", false)
  pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 3, "cursor after jj")

  vim.api.nvim_win_close(win, true)
end)

test("k moves cursor up", function()
  local entries = { { n = 1 }, { n = 2 }, { n = 3 } }
  picker.open(entries, {
    format = function(e) return "line " .. e.n end,
    on_select = function() end,
  })

  local win = vim.api.nvim_get_current_win()
  -- Move down first, then back up
  vim.api.nvim_feedkeys("jj", "x", false)
  local pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 3, "cursor after jj")

  vim.api.nvim_feedkeys("k", "x", false)
  pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 2, "cursor after k")

  vim.api.nvim_win_close(win, true)
end)

test("cursor clamps at boundaries", function()
  local entries = { { n = 1 }, { n = 2 }, { n = 3 } }
  picker.open(entries, {
    format = function(e) return "line " .. e.n end,
    on_select = function() end,
  })

  local win = vim.api.nvim_get_current_win()

  -- Move up from top → stays at 1
  vim.api.nvim_feedkeys("k", "x", false)
  local pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 1, "cursor clamped at top")

  -- Move to bottom and beyond
  vim.api.nvim_feedkeys("jjjjj", "x", false)
  pos = vim.api.nvim_win_get_cursor(win)
  assert_eq(pos[1], 3, "cursor clamped at bottom")

  vim.api.nvim_win_close(win, true)
end)

-- ---------------------------------------------------------------------------
-- 6. <CR> selects entry and closes window
-- ---------------------------------------------------------------------------
test("<CR> selects current entry and closes window", function()
  local selected = nil
  local entries = { { name = "first" }, { name = "second" }, { name = "third" } }
  picker.open(entries, {
    format = function(e) return e.name end,
    on_select = function(e) selected = e end,
  })

  local win = vim.api.nvim_get_current_win()
  -- Move to second entry, then select
  vim.api.nvim_feedkeys("j", "x", false)
  vim.api.nvim_feedkeys(vim.api.nvim_replace_termcodes("<CR>", true, false, true), "x", false)

  assert_true(selected ~= nil, "on_select should have been called")
  assert_eq(selected.name, "second", "should select second entry")
  assert_true(not vim.api.nvim_win_is_valid(win), "window should be closed")
end)

-- ---------------------------------------------------------------------------
-- 7. q closes window without selecting
-- ---------------------------------------------------------------------------
test("q closes window without selecting", function()
  local selected = nil
  local entries = { { name = "a" }, { name = "b" } }
  picker.open(entries, {
    format = function(e) return e.name end,
    on_select = function(e) selected = e end,
  })

  local win = vim.api.nvim_get_current_win()
  vim.api.nvim_feedkeys("q", "x", false)

  assert_eq(selected, nil, "on_select should not have been called")
  assert_true(not vim.api.nvim_win_is_valid(win), "window should be closed")
end)

-- ---------------------------------------------------------------------------
-- 8. <Esc> closes window without selecting
-- ---------------------------------------------------------------------------
test("<Esc> closes window without selecting", function()
  local selected = nil
  local entries = { { name = "a" }, { name = "b" } }
  picker.open(entries, {
    format = function(e) return e.name end,
    on_select = function(e) selected = e end,
  })

  local win = vim.api.nvim_get_current_win()
  vim.api.nvim_feedkeys(vim.api.nvim_replace_termcodes("<Esc>", true, false, true), "x", false)

  assert_eq(selected, nil, "on_select should not have been called")
  assert_true(not vim.api.nvim_win_is_valid(win), "window should be closed")
end)

-- ---------------------------------------------------------------------------
-- 9. Highlight is set on the selected line
-- ---------------------------------------------------------------------------
test("highlight is applied to the current line", function()
  local entries = { { n = 1 }, { n = 2 }, { n = 3 } }
  picker.open(entries, {
    format = function(e) return "line " .. e.n end,
    on_select = function() end,
  })

  local buf = vim.api.nvim_get_current_buf()
  local ns_id = vim.api.nvim_create_namespace("pyctags_picker")

  -- Check initial highlight on line 0 (first entry)
  local extmarks = vim.api.nvim_buf_get_extmarks(buf, ns_id, 0, -1, { details = true })
  assert_true(#extmarks > 0, "should have at least one extmark")
  assert_eq(extmarks[1][2], 0, "highlight should be on line 0 (first entry)")

  -- Move down and check highlight moved
  vim.api.nvim_feedkeys("j", "x", false)
  extmarks = vim.api.nvim_buf_get_extmarks(buf, ns_id, 0, -1, { details = true })
  -- After move, old highlight cleared and new one added
  local found_line_1 = false
  for _, em in ipairs(extmarks) do
    if em[2] == 1 then found_line_1 = true end
  end
  assert_true(found_line_1, "highlight should move to line 1 (second entry)")

  vim.api.nvim_win_close(0, true)
end)

-- ---------------------------------------------------------------------------
-- 10. Window config: border and style
-- ---------------------------------------------------------------------------
test("floating window has rounded border and minimal style", function()
  local entries = { { n = 1 }, { n = 2 } }
  picker.open(entries, {
    format = function(e) return tostring(e.n) end,
    on_select = function() end,
  })

  local win = vim.api.nvim_get_current_win()
  local config = vim.api.nvim_win_get_config(win)

  -- border can be a table of characters for "rounded"
  assert_true(config.border ~= nil, "border should be set")

  vim.api.nvim_win_close(win, true)
end)

-- ---------------------------------------------------------------------------
-- 11. Format function is called for each entry
-- ---------------------------------------------------------------------------
test("format function is called for each entry", function()
  local format_calls = 0
  local entries = { { v = "x" }, { v = "y" }, { v = "z" } }
  picker.open(entries, {
    format = function(e)
      format_calls = format_calls + 1
      return "formatted:" .. e.v
    end,
    on_select = function() end,
  })

  assert_eq(format_calls, 3, "format should be called 3 times")

  local buf = vim.api.nvim_get_current_buf()
  local lines = vim.api.nvim_buf_get_lines(buf, 0, -1, false)
  assert_eq(lines[1], "formatted:x", "first formatted line")
  assert_eq(lines[2], "formatted:y", "second formatted line")
  assert_eq(lines[3], "formatted:z", "third formatted line")

  vim.api.nvim_win_close(0, true)
end)

-- ---------------------------------------------------------------------------
-- 12. WinLeave autocmd is registered
-- ---------------------------------------------------------------------------
test("WinLeave autocmd is registered on the buffer", function()
  local entries = { { n = 1 }, { n = 2 } }
  picker.open(entries, {
    format = function(e) return tostring(e.n) end,
    on_select = function() end,
  })

  local buf = vim.api.nvim_get_current_buf()
  local autocmds = vim.api.nvim_get_autocmds({ buffer = buf, event = "WinLeave" })
  assert_true(#autocmds > 0, "WinLeave autocmd should be registered")

  vim.api.nvim_win_close(0, true)
end)

-- ---------------------------------------------------------------------------
-- 13. PycTagsPickerSel highlight group exists
-- ---------------------------------------------------------------------------
test("PycTagsPickerSel highlight group is defined", function()
  local hl = vim.api.nvim_get_hl(0, { name = "PycTagsPickerSel" })
  assert_true(hl.link ~= nil or next(hl) ~= nil, "PycTagsPickerSel should be defined")
end)

-- ---------------------------------------------------------------------------
-- Summary
-- ---------------------------------------------------------------------------
io.write(string.format("\n=== Results: %d passed, %d failed ===\n\n", passed, failed))

if failed > 0 then
  for _, e in ipairs(errors) do
    io.write("  FAILED: " .. e.name .. "\n    " .. e.err .. "\n")
  end
  io.write("\n")
  vim.cmd("cquit 1")
else
  vim.cmd("qall!")
end
