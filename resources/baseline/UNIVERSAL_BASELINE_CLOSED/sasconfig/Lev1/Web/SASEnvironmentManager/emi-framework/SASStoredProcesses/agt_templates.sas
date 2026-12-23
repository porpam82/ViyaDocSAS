/***************************************************/
/* Copyright (c) 2014 SAS Institute Inc.           */
/* SAS Campus Drive, Cary, NC, USA                 */
/* All Rights Reserved                             */
/***************************************************/

*ProcessBody;

%global _DEBUG
        _EVBEGIN
        _EVEND
        _EVWHERE
        _EVDEBUG
        _TZONEOFF
        _EVODSDEST
        _EVODSSTYLE
        _EVSHOWPARM
        FNOTE1
        FNOTE2
        FNOTE3
        TITLE1
        TITLE2;

* End EG generated code;

%evdm_kickstart();
%include "&SASEVCONFIGDIR/Datamart/EVDMAUTOEXEC_STP.sas";

ods _ALL_ CLOSE;

%evodssetopt(evdest=&_evodsdest,style=&_evodsstyle);
%evgopts;

%evspinit;

%STPBEGIN;
libname evdb "&sasevconfigdir/Datamart/evdb";

%evreport(evdb.eam_alert_definition,cl_nam=resource_id name description,period=ASIS,
        procopt=%nrquote(style(column)=[just=left]),
        formats=%nrquote(resource_id proto2type.),begin=.,end=NA,showparm=&_evshowparm.,
        where=%nrquote(parent_id EQ 0),
        title1=%nrquote(SAS Environment Manager Service Architecture),
        title2=%nrquote(Monitoring Defaults: Alert Definitions),
        fnote1=%nrquote(Some resources may not have id to name mappings if not discovered));

libname evdb;

%stpend;

