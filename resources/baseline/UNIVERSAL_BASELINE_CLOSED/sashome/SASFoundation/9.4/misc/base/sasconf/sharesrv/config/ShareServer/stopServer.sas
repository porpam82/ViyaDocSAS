/*
 *    Stop a SAS/SHARE server
 */

/*
 *   Find the information about this share server in the metadata and use that information
 *   for the information on the proc server.
 */
 
%let SVRTYPE=SHAR;
%let SVRNAME=@sharesrv.server.name@;

%inc "@server.sharesrv.findserver.file.name@";

/*
 *   Stop the server listening on the port defined in the metadata
 *
 *   Note that currently the value of the environment must contain the "__xxxx" syntax if a true port number is specified (as opposed to a service name).
 *   This may change in the future. 
 */
proc operate id=&port user=_prompt_; stop server; run;
