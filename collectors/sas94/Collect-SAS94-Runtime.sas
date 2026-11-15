/*
  SAS 9.4 runtime evidence collector -- run in the session to document.

  Set the global SAS94_OUTPUT_DIR macro variable to an EXISTING output parent,
  or set the environment variable of the same name before starting SAS.
  A new runtime-<timestamp>-<UUID> subdirectory is created on every run.

  Example:
    %let SAS94_OUTPUT_DIR=C:\Temp\SAS94-Recolha;
    %include "C:\Collectors\Collect-SAS94-Runtime.sas";

  This records the current session, not every SAS service on this machine.
  Run separately in the configured batch/workspace/stored-process contexts
  that need to be documented. It never changes server configuration.

  Run without an existing custom PROC PRINTTO log destination: PRINTTO is
  temporarily used for the two reporting procedures and resets to the
  standard SAS log afterwards. Procedure logs use the session's encoding;
  CSV files explicitly use UTF-8. SOURCE/SOURCE2 and macro tracing options
  are temporarily disabled and their previous values are restored.

  No Instructions.html, template example values, unrestricted option dump,
  autoexec source, or authentication options are read. Output is private
  operational evidence (hostnames, paths and licence/site information).
*/

%macro sas94_collect_runtime;
  %local _s94r_saved _s94r_ready _s94r_dir _s94r_data_rc _s94r_library_rc
         _s94r_library_count _s94r_product_rc _s94r_setinit_rc
         _s94r_product_route_rc _s94r_setinit_route_rc;
  %let _s94r_saved=%sysfunc(getoption(source,keyword))
                   %sysfunc(getoption(source2,keyword))
                   %sysfunc(getoption(mprint,keyword))
                   %sysfunc(getoption(mlogic,keyword))
                   %sysfunc(getoption(symbolgen,keyword));
  options nosource nosource2 nomprint nomlogic nosymbolgen;
  %let _s94r_ready=0;
  %let _s94r_library_count=0;
  %let _s94r_product_rc=.;
  %let _s94r_setinit_rc=.;

  data _null_;
    length root child output_dir $2048 folder $96 parent_ref check_ref $8;
    array refs[6] $8 _temporary_
      ('s94rctx' 's94ropt' 's94rlib' 's94rsts' 's94rprd' 's94rlic');
    array names[6] $40 _temporary_
      ('runtime-context.csv' 'runtime-options.csv' 'runtime-libraries.csv'
       'runtime-status.csv' 'product-status.log' 'setinit.log');

    root='';
    if symexist('SAS94_OUTPUT_DIR') then root=symget('SAS94_OUTPUT_DIR');
    if missing(root) then root=sysget('SAS94_OUTPUT_DIR');
    if missing(root) then do;
      put 'ERROR: Set SAS94_OUTPUT_DIR to an existing output parent directory.';
      stop;
    end;
    if lengthn(root)>1800 then do;
      put 'ERROR: SAS94_OUTPUT_DIR is too long for this collector.';
      stop;
    end;

    /* Do not replace filerefs owned by the calling session. */
    do i=1 to dim(refs);
      if fileref(refs[i])<=0 then do;
        put 'ERROR: Collector fileref is already assigned: ' refs[i];
        stop;
      end;
    end;
    parent_ref='';
    rc=filename(parent_ref,strip(root));
    if rc ne 0 then do;
      put 'ERROR: Cannot assign the output parent directory.';
      stop;
    end;
    did=dopen(parent_ref);
    if did=0 then do;
      rc=filename(parent_ref);
      put 'ERROR: SAS94_OUTPUT_DIR must be an existing accessible directory.';
      stop;
    end;
    rc=dclose(did);
    rc=filename(parent_ref);

    folder=cats('runtime-',compress(put(datetime(),e8601dt19.),':-'),
                '-',compress(uuidgen(),'-'));
    child=catx('/',strip(root),strip(folder));
    check_ref='';
    rc=filename(check_ref,strip(child));
    if rc ne 0 then do;
      put 'ERROR: Cannot check the new output directory.';
      stop;
    end;
    did=dopen(check_ref);
    if did>0 then do;
      rc=dclose(did);
      rc=filename(check_ref);
      put 'ERROR: Unique output directory already exists; nothing overwritten.';
      stop;
    end;
    rc=filename(check_ref);
    output_dir=dcreate(strip(folder),strip(root));
    if missing(output_dir) then do;
      put 'ERROR: Cannot create a new runtime output directory.';
      stop;
    end;
    do i=1 to dim(refs);
      rc=filename(refs[i],catx('/',strip(output_dir),names[i]));
      if rc ne 0 then do;
        do j=1 to i;
          clear_rc=filename(refs[j]);
        end;
        put 'ERROR: Cannot assign runtime output files.';
        stop;
      end;
    end;
    call symputx('_s94r_dir',output_dir,'L');
    call symputx('_s94r_ready',1,'L');
  run;

  %if &_s94r_ready=0 %then %goto s94r_finish;

  data _null_;
    length timestamp $32 host $256 source $80 key $40 value $4096 status $48;
    array macro_names[6] $24 _temporary_
      ('SYSVLONG4' 'SYSVER' 'SYSSCP' 'SYSSCPL' 'SYSJOBID' 'SYSPROCESSNAME');
    array option_names[12] $16 _temporary_
      ('CONFIG' 'AUTOEXEC' 'WORK' 'MEMSIZE' 'SORTSIZE' 'SUMSIZE' 'CPUCOUNT'
       'THREADS' 'ENCODING' 'LOCALE' 'TIMEZONE' 'FULLSTIMER');
    timestamp=put(datetime(),e8601dt26.6);
    host=symget('SYSHOSTNAME');
    if missing(host) then host=sysget('COMPUTERNAME');
    if missing(host) then host=sysget('HOSTNAME');
    sensitive=prxparse('/(password|passwd|pwd|metapass|secret|token|api[ _-]?key|private[ _-]?key)\s*(=|:|\s)|:\/\/[^\/\s]*@|jdbc:|[a-z][a-z0-9+.-]*:\/\/\S*[?#]/i');

    file s94rctx encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,source,key,value,status';
    source='SAS automatic macro variable';
    do i=1 to dim(macro_names);
      key=macro_names[i];
      value='';
      if symexist(strip(key)) then value=symget(strip(key));
      link safe_value;
      put timestamp host source key value status;
    end;
    source='SAS environment variable (not an inferred installation path)';
    key='SASROOT';
    value=sysget('SASROOT');
    link safe_value;
    put timestamp host source key value status;
    source='Collector';
    key='scope';
    value='Active SAS session only; options and libraries may differ by server context.';
    status='information';
    put timestamp host source key value status;
    key='timestamp_basis';
    value='SAS session local wall-clock time; no UTC conversion was inferred.';
    put timestamp host source key value status;
    key='procedure_log_encoding';
    value=getoption('ENCODING');
    put timestamp host source key value status;

    file s94ropt encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,source,key,value,status';
    source='GETOPTION in the active SAS session';
    do i=1 to dim(option_names);
      key=option_names[i];
      value=getoption(strip(key));
      link safe_value;
      put timestamp host source key value status;
    end;
    stop;

  safe_value:
    status='ok';
    if missing(value) then status='not_available';
    else if prxmatch(sensitive,value)>0 then do;
      value='';
      status='omitted_sensitive_pattern';
    end;
    else if lengthn(value)>=vlength(value) then do;
      value='';
      status='omitted_possible_truncation';
    end;
    return;
  run;
  %let _s94r_data_rc=&syserr;

  data _null_;
    file s94rlib encoding='utf-8' lrecl=32767;
    put 'timestamp,host,source,libref,engine,path,status';
  run;
  data _null_;
    length timestamp $32 host $256 source $80 safe_path $4096 status $48;
    retain count 0 sensitive;
    set sashelp.vlibnam(keep=libname engine path) end=last;
    if _n_=1 then
      sensitive=prxparse('/(password|passwd|pwd|metapass|secret|token|api[ _-]?key|private[ _-]?key)\s*(=|:|\s)|:\/\/[^\/\s]*@|jdbc:|[a-z][a-z0-9+.-]*:\/\/\S*[?#]/i');
    timestamp=put(datetime(),e8601dt26.6);
    host=symget('SYSHOSTNAME');
    if missing(host) then host=sysget('COMPUTERNAME');
    if missing(host) then host=sysget('HOSTNAME');
    source='SASHELP.VLIBNAM: libraries assigned in this session';
    safe_path=path;
    status='ok';
    if missing(safe_path) then status='path_not_exposed_by_engine';
    else if prxmatch(sensitive,safe_path)>0 then do;
      safe_path='';
      status='omitted_sensitive_pattern';
    end;
    else if lengthn(path)>=vlength(path) or lengthn(safe_path)>=vlength(safe_path) then do;
      safe_path='';
      status='omitted_possible_truncation';
    end;
    file s94rlib mod encoding='utf-8' dsd dlm=',' lrecl=32767;
    put timestamp host source libname engine safe_path status;
    count+1;
    if last then call symputx('_s94r_library_count',count,'L');
  run;
  %let _s94r_library_rc=&syserr;

  /* These are reporting procedures only; SETINIT is never used to apply a licence. */
  proc printto log=s94rprd new;
  run;
  %let _s94r_product_route_rc=&syserr;
  %if &_s94r_product_route_rc=0 %then %do;
    proc product_status;
    run;
    %let _s94r_product_rc=&syserr;
  %end;
  proc printto;
  run;

  proc printto log=s94rlic new;
  run;
  %let _s94r_setinit_route_rc=&syserr;
  %if &_s94r_setinit_route_rc=0 %then %do;
    proc setinit noalias;
    run;
    %let _s94r_setinit_rc=&syserr;
  %end;
  proc printto;
  run;

  data _null_;
    length timestamp $32 host $256 probe $48 source $160 status $48 detail $256;
    timestamp=put(datetime(),e8601dt26.6);
    host=symget('SYSHOSTNAME');
    if missing(host) then host=sysget('COMPUTERNAME');
    if missing(host) then host=sysget('HOSTNAME');
    file s94rsts encoding='utf-8' dsd dlm=',' lrecl=32767;
    put 'timestamp,host,probe,source,return_code,status,detail';
    probe='runtime_context_and_options';
    source='DATA step with explicitly selected automatic variables and GETOPTION';
    rc=input(symget('_s94r_data_rc'),best32.);
    detail='Unavailable and omitted values are marked in the individual CSV rows.';
    link result;
    probe='assigned_libraries';
    source='SASHELP.VLIBNAM (LIBNAME, ENGINE, PATH only)';
    rc=input(symget('_s94r_library_rc'),best32.);
    detail=cats('Rows written: ',symget('_s94r_library_count'));
    link result;
    probe='product_status_log_routing';
    source='PROC PRINTTO LOG (new, collector-owned file)';
    rc=input(symget('_s94r_product_route_rc'),best32.);
    detail='PRODUCT_STATUS runs only if its log routing succeeds without a warning.';
    link result;
    probe='product_status';
    source='PROC PRODUCT_STATUS';
    rc=input(symget('_s94r_product_rc'),best32.);
    detail='See product-status.log; installed products are session/installation evidence.';
    link result;
    probe='licence_status_log_routing';
    source='PROC PRINTTO LOG (new, collector-owned file)';
    rc=input(symget('_s94r_setinit_route_rc'),best32.);
    detail='SETINIT NOALIAS runs only if its log routing succeeds without a warning.';
    link result;
    probe='licence_status';
    source='PROC SETINIT NOALIAS';
    rc=input(symget('_s94r_setinit_rc'),best32.);
    detail='See setinit.log; licensed products do not prove installation or active use.';
    link result;
    stop;
  result:
    if missing(rc) then status='not_run';
    else if rc=0 then status='ok';
    else if rc<=4 then status='warning_review_log';
    else status='error_review_log';
    put timestamp host probe source rc status detail;
    return;
  run;

  data _null_;
    array refs[6] $8 _temporary_
      ('s94rctx' 's94ropt' 's94rlib' 's94rsts' 's94rprd' 's94rlic');
    do i=1 to dim(refs);
      rc=filename(refs[i]);
    end;
  run;
  %put NOTE: SAS94 runtime evidence directory: %superq(_s94r_dir);
  %put NOTE: Review runtime-status.csv and procedure logs before treating this collection as complete.;

%s94r_finish:
  options &_s94r_saved;
%mend sas94_collect_runtime;

%sas94_collect_runtime;
