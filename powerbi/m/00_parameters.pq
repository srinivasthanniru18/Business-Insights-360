/*
  Power Query M — Project Parameters & Dependency Order
  Author: Thanniru Srinivas (independent rebuild)
  How to create parameters in Power BI Desktop:
    Home -> Transform data -> Manage Parameters -> New Parameter
    Create each parameter below with exact name and Text type.
*/

// Parameter 1: pServer (Text) -> "localhost:3306"
"localhost:3306" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// Parameter 2: pRawDatabase (Text) -> "gdb041"
"gdb041" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// Parameter 3: pReportingDatabase (Text) -> "bi360"
"bi360" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// Parameter 4: pExcelFolder (Text) -> local path to DataSet folder (set on your own machine)
"<path-to-your-DataSet-folder>" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]

// Parameter 5: pFinanceDatabase (Text, optional/pending) -> "gdb056"
"gdb056" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]
