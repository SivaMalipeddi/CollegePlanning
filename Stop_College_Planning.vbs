Option Explicit
Dim shell, files, result
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
shell.CurrentDirectory = files.GetParentFolderName(WScript.ScriptFullName)
On Error Resume Next
result = shell.Run("pythonw.exe -m college_planner --stop", 0, True)
If Err.Number <> 0 Or result <> 0 Then
    MsgBox "College Journey could not verify the running server. See the README for the terminal command.", 48, "College Journey"
Else
    MsgBox "College Journey is stopped. You can close its browser tab.", 64, "College Journey"
End If
