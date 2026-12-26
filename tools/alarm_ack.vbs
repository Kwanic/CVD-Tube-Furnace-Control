Option Explicit
' Run-Alarm.cmd <left|right> <mock|armed>
' Exit 0 for simulation, no pending alarm or verified acknowledgement.
' Exit 1 for blocked/failed actions and 2 for operator cancellation or timeout.
' Only the queued, armed panel command may request live mode.
Const sourceDevice = 2, maxAgeSeconds = 5, newFlag = 4096
Const goodQuality = 192, unsignedByte = 17
Const confirmSeconds = 20, setForeground = 65536, topMost = 262144
Dim label, prefix, device, mode, server, group, points
Dim connected, attempted, writeError
connected = False
attempted = False
writeError = False
label = "Alarm"

Sub Finish(code, message)
    On Error Resume Next
    If connected Then server.Disconnect
    WScript.Echo label & " | " & Replace(Replace(message, vbCr, " "), vbLf, " ")
    WScript.Quit code
End Sub

If WScript.Arguments.Count <> 2 Then Finish 1, "Expected a zone and operating mode."
Select Case WScript.Arguments(0)
    Case "left"
        device = "ID001"
        label = "LEFT " & device
    Case "right"
        device = "ID002"
        label = "RIGHT " & device
    Case Else
        Finish 1, "Invalid zone. No command sent."
End Select
mode = WScript.Arguments(1)
If mode = "mock" Then Finish 0, "Simulation only. No alarm command sent."
If mode <> "armed" Then Finish 1, "Writes disarmed. No command sent."
prefix = "COM4." & device & "-3204."

' Any exception exits the entire live procedure. Never resume its write path.
On Error Resume Next
Call AcknowledgeOnce()
If Err.Number <> 0 Then
    If attempted Then
        Finish 1, "Acknowledgement unverified. Check the controller. " & Err.Description
    Else
        Finish 1, "No command sent. " & Err.Description
    End If
End If
On Error GoTo 0
Finish 1, "Alarm check did not finish. Check the controller."

Sub Require(condition, reason)
    If IsNull(condition) Or IsEmpty(condition) Then Err.Raise 5, "CVD", reason
    If Not condition Then Err.Raise 5, "CVD", reason
End Sub

Function FieldValue(tag, ByRef oldest)
    Dim item, value, quality, stamp, age
    Set item = points.Item(tag)
    Require item.ItemID = prefix & tag, "Unexpected OPC item."
    item.Read sourceDevice, value, quality, stamp
    Require IsNumeric(quality) And quality = goodQuality, "Bad OPC quality for " & tag
    Require VarType(stamp) = vbDate, "Missing OPC timestamp for " & tag
    age = DateDiff("s", stamp, Now)
    Require age >= 0 And age <= maxAgeSeconds, "Stale OPC data for " & tag
    If stamp < oldest Then oldest = stamp
    Require IsNumeric(value) And Not IsEmpty(value), "Invalid OPC data for " & tag
    FieldValue = CDbl(value)
End Function

Function CheckStatus(ByRef inputs)
    Dim oldest, state, demand, alarm1, pending, word, details
    Require server.ServerState = 1, "OPC server unavailable."
    oldest = Now
    inputs = FieldValue("STATUS.DigIPStatus", oldest)
    state = FieldValue("PROGRAMMER.Status", oldest)
    demand = FieldValue("CTRL.ActiveOut", oldest)
    alarm1 = FieldValue("ALARM.1.Out", oldest)
    pending = FieldValue("STATUS.NewAlarm", oldest)
    word = FieldValue("STATUS.InstStatus", oldest)
    Require DateDiff("s", oldest, Now) <= maxAgeSeconds, "Alarm check took too long."
    Require inputs >= 0 And inputs <= 65535 And Fix(inputs) = inputs, "Invalid digital status."
    Require server.ServerState = 1, "OPC server unavailable."
    details = "Status " & word & ", new alarm " & pending & ", AL1 " & alarm1 & "."
    If attempted Then
        If writeError Then Finish 1, "Write result uncertain. " & details & " Check the controller."
        If word <> 0 Or pending <> 0 Or alarm1 <> 0 Then
            Finish 1, "Alarm or status remains after acknowledgement. " & details
        End If
        If state <> 0 Or demand <> 0 Then Finish 1, "Program or output changed. Check the controller."
        Finish 0, "Acknowledged once. No active alarm reported."
    End If
    If word = 0 And pending = 0 And alarm1 = 0 Then Finish 0, "No pending alarm. No command sent."
    If word <> newFlag Or pending <> 1 Or alarm1 <> 0 Then
        Finish 1, "No command sent. " & details & " Review the controller."
    End If
    If state <> 0 Or demand <> 0 Then Finish 1, "No command sent. Requires RESET and zero heat demand."
    CheckStatus = word
End Function

Sub AcknowledgeOnce()
    Dim tag, ack, before, current, prompt, shell, answer, powerFlag, word
    Set server = CreateObject("Eurotherm.OPCAutomation.2")
    server.Connect "Eurotherm.ModbusServer.1"
    connected = True
    Set group = server.OPCGroups.Add("CVDAlarm" & device & CStr(Timer))
    Set points = CreateObject("Scripting.Dictionary")
    For Each tag In Array("STATUS.DigIPStatus", "PROGRAMMER.Status", "CTRL.ActiveOut", _
                          "ALARM.1.Out", "STATUS.NewAlarm", "STATUS.InstStatus")
        points.Add tag, group.OPCItems.AddItem(prefix & tag, points.Count + 1)
    Next
    word = CheckStatus(before)
    powerFlag = "clear"
    If (CLng(before) And 128) <> 0 Then powerFlag = "set"
    prompt = label & "   |   Status " & word & "   |   Power flag " & powerFlag & vbCrLf & vbCrLf & _
        "Acknowledge ALL alarms on this zone once?" & vbCrLf & _
        "This also clears the power failure flag." & vbCrLf & vbCrLf & _
        "Confirm only after investigating the cause at the controller." & vbCrLf & _
        "Acknowledgement does not correct a fault." & vbCrLf & _
        "No action after " & confirmSeconds & " seconds."
    Set shell = CreateObject("WScript.Shell")
    answer = shell.Popup(prompt, confirmSeconds, "CVD Control | Acknowledge alarms", _
                         vbYesNo + vbDefaultButton2 + vbExclamation + setForeground + topMost)
    If VarType(answer) <> vbInteger And VarType(answer) <> vbLong Then Finish 1, "Confirmation unavailable."
    If answer <> vbYes Then Finish 2, "Cancelled or timed out. No command sent."

    Set ack = group.OPCItems.AddItem(prefix & "STATUS.AckAllAlarms", points.Count + 1)
    Require ack.ItemID = prefix & "STATUS.AckAllAlarms", "Unexpected acknowledgement item."
    Require ack.CanonicalDataType = unsignedByte And ack.AccessRights = 3, "Unexpected acknowledgement type or permissions."
    word = CheckStatus(current)
    Require word = newFlag And current = before, "Controller state changed. Review the controller."

    ' This is the sole write in the program. Even after a write error, read
    ' back the controller once and never resend an ambiguous command.
    attempted = True
    On Error Resume Next
    Err.Clear
    ack.Write CByte(1)
    writeError = (Err.Number <> 0)
    On Error GoTo 0
    WScript.Sleep 1200
    word = CheckStatus(current)
End Sub
