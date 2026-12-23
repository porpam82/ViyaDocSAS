/*
 *    Start a SAS/SHARE server
 */

/* Get the list of libraries to assign on this server */ 
%inc "@server.sharesrv.shareserver.usermods.file.name@";

/* Start a remote secured SAS/SHARE server that requires user login  */
/* name and password specified by the client.                        */

%let tcpsec=_secure_;              /* Require user loginid/password  */

/*
 *   Find the information about this share server in the metadata and use that information
 *   for the information on the proc server.
 */
 
%let SVRTYPE=SHAR;
%let SVRNAME=@sharesrv.server.name@;

%inc "@server.sharesrv.findserver.file.name@";

/*
 *   Start the server listening on the port defined in the metadata
 *
 *   Note that currently the value of the environment must contain the "__xxxx" syntax if a true port number is specified (as opposed to a service name).
 *   This may change in the future. 
 */
proc server server=&PORT authenticate=req;
run;
