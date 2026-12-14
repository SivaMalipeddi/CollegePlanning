Option Explicit
Dim shell, files, workspace
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
workspace = files.GetParentFolderName(WScript.ScriptFullName)
shell.CurrentDirectory = workspace
On Error Resume Next
shell.Run "pythonw.exe -m college_planner --open", 0, False
If Err.Number <> 0 Then
    MsgBox "College Journey needs Python 3 on your PATH. Open README.md in this folder for the launch command.", 48, "College Journey"
End If
