#  ***************************************************************************/
#  *                                                                         */
#  *                      SGMG User Options File                             */
#  *                                                                         */
#  * The following options are needed to use SSL:                            */
#  *  SSLCALISTLOC  is the location of the PEM file containing all           */
#  *                Root CAs certificates.                                   */
#  *  SSLCERTLOC    is the location of the PEM file containing the server's  */
#  *                certificate.                                             */
#  *  SSLPVTKEYLOC  is the location of the PEM file containing the server's  */
#  *                private key.                                             */
#  *  SSLPVTKEYPASS is the server's private key password (if needed)         */
#  *                                                                         */
#  *  Make sure the SSL options are specified using options instead of       */
#  *  environment variables so that the values are not passed to jobs        */
#  *  started by SGMG.                                                       */
#  *                                                                         */
#  * The following environment variable is optional                          */
#  *  SSLMODE       is the SAS SSL mode to use if different from default     */
#  *                SSLMODESP800131A (default)                               */
#  *                SSLMODESUITEB192                                         */
#  *                SSLMODESUITEB128                                         */
#  *                SSLMODEDEPRECATED                                        */
#  *                                                                         */
#  ***************************************************************************/
#  USERMODS_OPTIONS='-SSLCALISTLOC "<path_to_SASHome>/SASSecurityCertificateFramework/1.1/cacerts/trustedcerts.pem" \
#                    -SSLCERTLOC "<path_to_PEM_file_containing_server_certificate>" \
#                    -SSLPVTKEYLOC "<path_to_PEM_file_containing_server_private_key>" \
#                    -SSLPVTKEYPASS "<server_private_key_password_if_used>"'
#
#  SSLMODE="SSLMODESP800131A"
#  export SSLMODE
