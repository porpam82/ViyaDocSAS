#!/usr/bin/python
##************************************************************
##
## Script to shutdown the grid.
##
## Expects user that runs script is a grid administrator
##
## Change Date: 2018-10-05
##************************************************************
import requests
import json
import sys
import getpass
import base64
import time

#
# Get parameters
#
user="";
pwd="";

#
# Create grid URL from configuration properties
#
masterNames = "sasserver01.engage.sas.com, sasserver03.engage.sas.com, sasserver04.engage.sas.com";
masterNameArray = masterNames.split(',');
gridURL = "http://" + masterNameArray[0].strip() + ":8901";


for index in range(len(sys.argv)):
    if (sys.argv[index] == '-user'):
        user=sys.argv[index+1]
    elif (sys.argv[index] == '-pwd'):
        pwd=sys.argv[index+1]
    elif (sys.argv[index] == '-gridURL'):
        gridURL=sys.argv[index+1]

if (len(user) == 0):
    user=input("Username: ")

if (len(pwd) == 0):
    pwd=getpass.getpass("Password: ")

if (len(gridURL) == 0):
    gridURL=input("Grid URL: ")


#
# Base64 encode the username & password for Basic authentication
#
userpass = user + ":" + pwd
basicAuthVal = base64.b64encode(userpass.encode()).decode("utf-8", "ignore")

#
# Create the request URL and authorization header
#
url = gridURL + "/sasgrid/api/grid/state?value=canceled"

headers={"Authorization" : "Basic " + basicAuthVal}

#
# Output the request URL for the user
#
msg = "Using the following URL for request: " + url
print(msg)

#
# Perform the request
#
response = requests.put(url, headers=headers)

if (response.status_code == 204):
    print ("Grid stopped successfully")
else:
    print ("Failed to stop grid")
    print ("Status code was %d" % response.status_code)
    print (response.text)

