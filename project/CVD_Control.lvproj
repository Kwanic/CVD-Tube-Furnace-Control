<?xml version='1.0' encoding='UTF-8'?>
<Project Type="Project" LVVersion="26008000">
	<Property Name="NI.LV.All.SaveVersion" Type="Str">Editor version</Property>
	<Property Name="NI.LV.All.SourceOnly" Type="Bool">true</Property>
	<Property Name="NI.Project.Description" Type="Str">CVD control panel Version 2.0. Created by Zhikuan Zhang, December 2026. Independent zone recipes, paired program controls, temperature rates, profiles and retained OPC / DAQ interfaces.</Property>
	<Item Name="My Computer" Type="My Computer">
		<Property Name="IOScan.Faults" Type="Str"></Property>
		<Property Name="IOScan.NetVarPeriod" Type="UInt">100</Property>
		<Property Name="IOScan.NetWatchdogEnabled" Type="Bool">false</Property>
		<Property Name="IOScan.Period" Type="UInt">10000</Property>
		<Property Name="IOScan.PowerupMode" Type="UInt">0</Property>
		<Property Name="IOScan.Priority" Type="UInt">9</Property>
		<Property Name="IOScan.ReportModeConflict" Type="Bool">true</Property>
		<Property Name="IOScan.StartEngineOnDeploy" Type="Bool">false</Property>
		<Property Name="server.app.propertiesEnabled" Type="Bool">true</Property>
		<Property Name="server.control.propertiesEnabled" Type="Bool">true</Property>
		<Property Name="server.tcp.enabled" Type="Bool">false</Property>
		<Property Name="server.tcp.port" Type="Int">0</Property>
		<Property Name="server.tcp.serviceName" Type="Str">My Computer/VI Server</Property>
		<Property Name="server.tcp.serviceName.default" Type="Str">My Computer/VI Server</Property>
		<Property Name="server.vi.callsEnabled" Type="Bool">true</Property>
		<Property Name="server.vi.propertiesEnabled" Type="Bool">true</Property>
		<Property Name="specify.custom.address" Type="Bool">false</Property>
		<Item Name="Append_Experiment_Log.vi" Type="VI" URL="Append_Experiment_Log.vi"/>
		<Item Name="Apply_Holdback.vi" Type="VI" URL="Apply_Holdback.vi"/>
		<Item Name="CVD_Control.vi" Type="VI" URL="CVD_Control.vi"/>
		<Item Name="CVD_Panel_Analysis.vi" Type="VI" URL="CVD_Panel_Analysis.vi"/>
		<Item Name="CVD_Recipe_Permission.vi" Type="VI" URL="CVD_Recipe_Permission.vi"/>
		<Item Name="CVD_Sync_Finalize.vi" Type="VI" URL="CVD_Sync_Finalize.vi"/>
		<Item Name="CVD_Sync_Policy.vi" Type="VI" URL="CVD_Sync_Policy.vi"/>
		<Item Name="CVD_Sync_Recipe_Match.vi" Type="VI" URL="CVD_Sync_Recipe_Match.vi"/>
		<Item Name="CVD_Sync_Runtime.vi" Type="VI" URL="CVD_Sync_Runtime.vi"/>
		<Item Name="Dwell_Minutes_To_Milliseconds.vi" Type="VI" URL="Dwell_Minutes_To_Milliseconds.vi"/>
		<Item Name="MFC_DAQ_Backend.vi" Type="VI" URL="MFC_DAQ_Backend.vi"/>
		<Item Name="MFC_Feedback_Read.vi" Type="VI" URL="MFC_Feedback_Read.vi"/>
		<Item Name="OPC_Read_Number.vi" Type="VI" URL="OPC_Read_Number.vi"/>
		<Item Name="OPC_Write_Number.vi" Type="VI" URL="OPC_Write_Number.vi"/>
		<Item Name="OPC_Write_Status.vi" Type="VI" URL="OPC_Write_Status.vi"/>
		<Item Name="Recipe_File_IO.vi" Type="VI" URL="Recipe_File_IO.vi"/>
		<Item Name="Recipe_OPC_Backend.vi" Type="VI" URL="Recipe_OPC_Backend.vi"/>
		<Item Name="Recipe_OPC_Right_Backend.vi" Type="VI" URL="Recipe_OPC_Right_Backend.vi"/>
		<Item Name="Validate_Holdback.vi" Type="VI" URL="Validate_Holdback.vi"/>
		<Item Name="Validate_Recipe_Command.vi" Type="VI" URL="Validate_Recipe_Command.vi"/>
		<Item Name="Validate_UI_Number.vi" Type="VI" URL="Validate_UI_Number.vi"/>
		<Item Name="Validate_UI_Recipe.vi" Type="VI" URL="Validate_UI_Recipe.vi"/>
		<Item Name="Aux_Command.vi" Type="VI" URL="Aux_Command.vi"/>
		<Item Name="Aux_Read_Pressure.vi" Type="VI" URL="Aux_Read_Pressure.vi"/>
		<Item Name="Dependencies" Type="Dependencies"/>
		<Item Name="Build Specifications" Type="Build"/>
	</Item>
</Project>
