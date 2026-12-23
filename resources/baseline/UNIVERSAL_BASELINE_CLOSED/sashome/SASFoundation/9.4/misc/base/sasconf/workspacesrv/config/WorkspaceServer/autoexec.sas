/* 
 * autoexec.sas
 *
 *    This autoexec file include sas files relevent to this application server.
 *
 *    Do NOT modify this file.  Any additions or changes should be made in 
 *    autoexec_usermods.sas.
 */

/* Include autoexec files */
%include "@config.lev.appservercontext.autoexec.file@";
%include "@workspacesrv.autoexec.usermods.file@";
