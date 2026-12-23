/*
 *  This SAS program will query the metadata server for a named server, and will extract the host and port information to access this server.
 *
 *  This program is intended to be run as part of the scripts that start the individual servers so that the information about ports/etc. need to only be
 *  maintained in one place, ie. the metadata.
 *
 *  Input:
 *         The metadata options must be set appropriately (METAREPOSITORY, METAUSER, METAPASS, METAPORT, etc.)
 *         
 *          SVRNAME = This environment variable will contain the name of the server to find.  It should be set on the sas command line using the
 *                             -set syntax.
 *          SVRTYPE  = An environment variable that indicates the type of server being looked for.    It should be set on the sas command line using the
 *                             -set syntax.
 *                             Available settings (with meanings in parens):  OLAP (OLAP Server), OMA (Metadata), STP (Stored Process), CNCT (Connect), WORK (workspace), SHAR (SAS/SHARE server)
 *          INFOSCR = The name of the script file to create.  It should be set on the sas command line using the
 *                             -set syntax.
 *
 *  Output:
 *
 *         A script file will be created that contains statements to set the port number environment variable for this type of server.
 *
 *          This script will set an environment variable to the port number for this server.  The environment variable name will be created identically to the name of the bat file.
 *         
 */
 
/*
 *  Assign some temporary filenames
 */

filename request temp;
filename response temp lrecl=1024;
filename map temp encoding="UTF-8";

/*
 *   Build the metadata request
 */

%let SEARCH=@Name=%str(%'&SVRNAME%');
%put SEARCH= &SEARCH;

data _null_;
   file request;
   put "<GetMetadataObjects>";

   length reposid $200;
   if sysget('SHARESRVFQID') = "unknown" then
     reposid = "<ReposId>$METAREPOSITORY</ReposId>";
   else do
     reposid = "<ReposId>A0000001." || substr(sysget('SHARESRVFQID'),1,8) || "</ReposId>";
   end;
   put reposid;   
   
   /* 
    *   Share Servers live outside of SAS application servers and thus we must use a ServerComponent search
    *   if that is the current server being looked for.
    *
    *   Note:  Because of the current state of the SAS/Share server resource template, this code looks for a property name off of the
    *   connection that contains the appropriate information for the port or service name.  This will be changed when
    *   the template is fixed.
    */
    
   if upcase(symget('SVRTYPE')) = "SHAR" then do;
      put "<Type>ServerComponent</Type>";
   end;
   else do;
      put "<Type>LogicalServer</Type>";
   end;
        
   put "<Objects/>";
   put "<ns>SAS</ns>";
   put "<Flags>388</Flags>";
   put "<Options>";
   put "%bquote(<XMLSelect search="&SEARCH"/>)";
   put "<Templates>";
   put "%bquote(<LogicalServer Id="""" Name="""">)";
   put "<UsingComponents/>";
   put "</LogicalServer>";
   put "%bquote(<ServerComponent Id="""" Name="""">)";
   put "<SourceConnections/>";
   put "</ServerComponent>";
   put "%bquote(<SASClientConnection Id="""" Name="""" Port="""" Service="""">)";
   put "%bquote(<Properties search=""@PropertyName='Server'""/>)";
   put "</SASClientConnection>";
   put "%bquote(<TCPIPConnection Id="""" Name="""" Port="""" Service=""""/>)";
   put "%bquote(<Property Id="""" Name="""" DefaultValue=""""/>)";
   put "</Templates>";
   put "</Options>";
   put "</GetMetadataObjects>";
   run;

/*
 *   Issue the request
 */

proc metadata
  in=request
  out=response;
  run;

data _null_;
   infile response;
   input;
   put _infile_;
   run;

/*
 *   Parse the response
 */

/*
 *  Build the XML Map file
 */

data _null_;
   file map;
   put '<?xml version="1.0" encoding="UTF-8"?>';
   put '<SXLEMAP version="1.0">';

   /*
    *   Will define a few tables inside this xml.
    *   First is the columns information.
    */

   put '<TABLE name="TCPIPConnections">';
   put "<TABLE_XPATH>//Objects/LogicalServer</TABLE_XPATH>";

   put '<COLUMN name="ServerId">';
   put "<XPATH>//Objects/LogicalServer@Id</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>50</LENGTH>';
   put '</COLUMN>';

   put '<COLUMN name="Port">';
   put "<XPATH>//Objects/LogicalServer/UsingComponents/ServerComponent/SourceConnections/TCPIPConnection@Port</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>8</LENGTH>';
   put '</COLUMN>';

   put '<COLUMN name="Service">';
   put "<XPATH>//Objects/LogicalServer/UsingComponents/ServerComponent/SourceConnections/TCPIPConnection@Service</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>50</LENGTH>';
   put '</COLUMN>';

   put '</TABLE>';

   put '<TABLE name="SASClientConnections">';
   put "<TABLE_XPATH>//Objects/LogicalServer</TABLE_XPATH>";

   put '<COLUMN name="ServerId">';
   put "<XPATH>//Objects/LogicalServer@Id</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>50</LENGTH>';
   put '</COLUMN>';

   put '<COLUMN name="Port">';
   put "<XPATH>//Objects/LogicalServer/UsingComponents/ServerComponent/SourceConnections/SASClientConnection@Port</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>8</LENGTH>';
   put '</COLUMN>';

   put '<COLUMN name="Service">';
   put "<XPATH>//Objects/LogicalServer/UsingComponents/ServerComponent/SourceConnections/SASClientConnection@Service</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>50</LENGTH>';
   put '</COLUMN>';

   put '</TABLE>';
   
   put '<TABLE name="SHAREClientConnections">';
   put "<TABLE_XPATH>//Objects/ServerComponent</TABLE_XPATH>";
        
   put '<COLUMN name="ServerId">';
   put "<XPATH>//Objects/ServerComponent@Id</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>50</LENGTH>';
   put '</COLUMN>';
        
   put '<COLUMN name="ServerName">';
   put "<XPATH>//Objects/ServerComponent/SourceConnections/SASClientConnection/Properties/Property@DefaultValue</XPATH>";
   put '<TYPE>character</TYPE>';
   put '<DATATYPE>STRING</DATATYPE>';
   put '<LENGTH>17</LENGTH>';
   put '</COLUMN>';
        
   put '</TABLE>';
   put '</SXLEMAP>';
   run;

libname response xml xmlmap=map;

/*
 *    Connections in the metadata contain the port information.   Most SAS servers use TCP as the connection type.  SAS/Connect is more flexible
 *    and thus is modelled different, ie. it uses SASClientConnection objects instead of TCPIPConnection objects.   Based on the type passed, access
 *    the correct information.   SAS/Share also uses SASClientConnection objects and has some additional difference because of the nuances of
 *    the specification of the information.
 */
 
%macro buildSCR;

%if &SVRTYPE=CNCT %then %do;

data _null_;
  set response.SASClientConnections;
  call symput("port",port);
  call symput("ServerId",ServerId);
  run;
  
%end;
%else %if &SVRTYPE=SHAR %then %do;
  %put Note: Using SAS/SHARE Connection.;

data _null_;
  set response.SHAREClientConnections;
  if index(ServerName,'.') then
       port = scan(ServerName,2,'.');
  else
       port = ServerName;  
  call symput("port",port);
  call symput("ServerId",ServerId);
  run;
  
%end;
%else %do;
  %put Note: Using TCPIP Connection.;

data _null_;
  set response.TCPIPConnections;
  call symput("port",port);
  call symput("ServerId",ServerId);
  run;  
  
%end;
%mend;
  
%buildSCR; 

/* clear refs */
libname response clear;  
filename request;
filename response;
filename map;
