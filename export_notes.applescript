-- export_notes.applescript
--
-- Exports every note in Apple Notes to a Markdown file (with a small
-- frontmatter header) so it can be used as the source corpus for a
-- local RAG pipeline.
--
-- HOW TO RUN:
--   1. Open "Script Editor" (Cmd+Space, type "Script Editor").
--   2. Paste this whole file in, then click the Run (▶) button.
--      (Or from Terminal:  osascript export_notes.applescript)
--   3. The first time you run it, macOS will ask for permission to let
--      Script Editor / Terminal control "Notes" -- click OK.
--   4. When it finishes you'll get a dialog telling you where the
--      exported .md files were written (default: ~/Documents/NotesExport).

set exportRoot to (POSIX path of (path to documents folder)) & "NotesExport/"
do shell script "mkdir -p " & quoted form of exportRoot

set noteCount to 0
set errorCount to 0
set errorLog to {}

tell application "Notes"
	repeat with anAccount in every account
		repeat with aFolder in every folder of anAccount
			set folderName to name of aFolder
			set safeFolder to my sanitizeFileName(folderName)
			set folderPath to exportRoot & safeFolder & "/"
			do shell script "mkdir -p " & quoted form of folderPath

			repeat with aNote in every note of aFolder
				set noteID to "unknown"
				try
					set noteName to name of aNote
					set noteBody to plaintext of aNote
					set noteCreated to (creation date of aNote) as string
					set noteModified to (modification date of aNote) as string
					set noteID to id of aNote as string

					set safeName to my sanitizeFileName(noteName)
					set idSuffix to my sanitizeFileName(my lastChars(noteID, 8))
					set filePath to folderPath & safeName & "-" & idSuffix & ".md"

					set fileContent to "---" & linefeed & ¬
						"title: " & my escapeYaml(noteName) & linefeed & ¬
						"folder: " & my escapeYaml(folderName) & linefeed & ¬
						"created: " & noteCreated & linefeed & ¬
						"modified: " & noteModified & linefeed & ¬
						"---" & linefeed & linefeed & noteBody

					set fileRef to open for access filePath with write permission
					set eof fileRef to 0
					write fileContent to fileRef as «class utf8»
					close access fileRef

					set noteCount to noteCount + 1
				on error errMsg number errNum
					set errorCount to errorCount + 1
					set end of errorLog to "Folder: " & folderName & " | Note ID: " & noteID & " | Error " & errNum & ": " & errMsg
				end try
			end repeat
		end repeat
	end repeat
end tell

if errorCount > 0 then
	set logPath to exportRoot & "_export_errors.log"
	set AppleScript's text item delimiters to linefeed
	set logText to errorLog as text
	set AppleScript's text item delimiters to ""
	set logRef to open for access logPath with write permission
	set eof logRef to 0
	write logText to logRef as «class utf8»
	close access logRef
end if

set summaryText to "Exported " & noteCount & " notes to:" & return & exportRoot
if errorCount > 0 then
	set summaryText to summaryText & return & return & errorCount & " note(s) failed. See _export_errors.log in that folder."
end if
display dialog summaryText buttons {"OK"} default button "OK"

on sanitizeFileName(theName)
	set allowedChars to "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 _-.()"
	set newName to ""
	repeat with c in theName
		if allowedChars contains (c as text) then
			set newName to newName & c
		else
			set newName to newName & "-"
		end if
	end repeat
	repeat while newName contains "--"
		set newName to my replaceText(newName, "--", "-")
	end repeat
	if newName starts with "-" then set newName to text 2 thru -1 of newName
	if newName is not "" and newName ends with "-" then set newName to text 1 thru -2 of newName
	if newName = "" then set newName to "Untitled"
	if (length of newName) > 100 then set newName to text 1 thru 100 of newName
	return newName
end sanitizeFileName

on escapeYaml(theText)
	set newText to my replaceText(theText, "\"", "'")
	set newText to my replaceText(newText, linefeed, " ")
	set newText to my replaceText(newText, return, " ")
	return "\"" & newText & "\""
end escapeYaml

on lastChars(theText, n)
	set L to length of theText
	if L <= n then return theText
	return text (L - n + 1) thru L of theText
end lastChars

on replaceText(theText, searchString, replacementString)
	set prevDelims to AppleScript's text item delimiters
	set AppleScript's text item delimiters to searchString
	set theItems to text items of theText
	set AppleScript's text item delimiters to replacementString
	set theText to theItems as text
	set AppleScript's text item delimiters to prevDelims
	return theText
end replaceText
