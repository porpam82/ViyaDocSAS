/* Write session encoding, with a Java-aware name, out to a file. */
%let encoding = %sysfunc(getOption(ENCODING));
%let javaEncoding = %sysfunc(getlocenc(JAVA_ENCODING));
data _null_;
   file "&sysparm" encoding=utf8;
   put "&encoding";
   put "&javaEncoding";
run;

%let host1="@iomsrv.olapserver.host@";
%let port1=@iomsrv.olapserver.port@;
%let uid1="%sysget(USERID)";
%let pw1="%sysget(PASSWORD)";


PROC OLAPOPERATE;
  CONNECT HOST=&host1 USERID=&uid1
          PW=&pw1 PORT=&port1 PROTOCOL=BRIDGE;
  list sessions; 
RUN;
