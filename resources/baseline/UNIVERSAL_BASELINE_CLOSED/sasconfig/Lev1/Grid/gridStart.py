#!/usr/bin/python
##************************************************************
##
## Script to read the hosts in the master state file and
## start the service on every host defined in the file.
##
## Expects the person who runs this script can ssh and start
## services on every machine in the grid.
##
## Expects this script to reside in the <config>/<LevX>/Grid
## directory.
##
## Change Date: 2018-10-05
##************************************************************
import json
import sys
import subprocess
import os

#
# Create the command that will start the grid on the host
#
gridStartCommand = "sgmg.sh"
gridStartCommandPt2 = ["start", ">", "/dev/null", "2>&1"]

#
# Get path parameters (set by SAS Deployment Wizard)
#
gridSharedDir="/opt/sas/swo";
sasConfigGridDir="/opt/sas/sasconfig/Lev1/Grid";

#
# Get command line parameters
#
for index in range(len(sys.argv)):
    if (sys.argv[index] == '-gridSharedDir'):
        gridSharedDir=sys.argv[index+1]
    elif (sys.argv[index] == '-sasConfigGridDir'):
        sasConfigGridDir=sys.argv[index+1]

if (len(gridSharedDir) == 0):
    gridSharedDir=input("Grid Shared Directory: ")

#
# If the sasConfigGridDir is missing assume script running
# from <config>/<LevX>/Grid directory
#
if (len(sasConfigGridDir) == 0):
    pathname = os.path.dirname(sys.argv[0])
    if (len(pathname) == 0):
        pathname='.'
    gridCommand = " " + os.path.abspath(pathname) + "/" + gridStartCommand
elif (sasConfigGridDir.endswith('/')):
    gridCommand = " " + sasConfigGridDir + gridStartCommand
else:
    gridCommand = " " + sasConfigGridDir + "/" + gridStartCommand

#
# Append the master state file name to the shared directory path
#
if (gridSharedDir.endswith('/')):
    masterStateFile = gridSharedDir + "sgmg.MasterState.json"
else:
    masterStateFile = gridSharedDir + "/sgmg.MasterState.json"

#
# Read in and parse the master state JSON
#
jsonFile = open(masterStateFile, "r", encoding="utf-8-sig")
state = json.loads(jsonFile.read())

#
# Start the service on every host in the JSON
#
for host in state['hosts']:
    print("Starting " + host['name'])
    command = ["ssh", host['name'], gridCommand] + gridStartCommandPt2
    result = subprocess.run(command, universal_newlines=True, stdout = subprocess.PIPE, stderr=subprocess.STDOUT)
    output = result.stdout
    print(host['name'] + ": Output - " + output)
    errors = ""
    if result.stderr is not None:
        errors = result.stderr
        print(host['name'] + ": Errors - " + errors)
