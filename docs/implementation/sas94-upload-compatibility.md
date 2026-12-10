# SAS 9.4 Collector upload compatibility

The SAS94 web workflow accepts the Collector's TAR.GZ/TGZ and uncompressed TAR
outputs, existing manifested ZIP packages and supported evidence JSON, and 7Z
archives containing Collector packages. Viya retains one primary TGZ/TAR.GZ.
The Collector itself and the Word templates are unchanged.

Creation and source editing share a file picker. In SAS94 mode, subsequent picker
selections and drag-and-drop additions retain previously selected files. The
visible list permits individual removal. Without JavaScript, select all files in
one picker operation. All uploads remain subject to the configured request size
and file-count limits; the displayed upload size applies to the entire request.

7Z is a transport wrapper, not evidence of infrastructure. The adapter discovers
expanded Collector envelopes and nested TAR/TAR.GZ/TGZ/ZIP packages, reuses the
existing manifest/checksum validation and consolidates only compatible customer
and environment identities. Duplicate expanded/packaged copies of the same
collection are recognised by their payload fingerprint. Other wrapper files,
such as terminal transcripts, do not become inferred infrastructure facts.
The original 7Z remains an immutable authenticated source; transport provenance
records its hash and the member origin without replacing original evidence hashes.

Extraction rejects encrypted archives, links, special files, unsafe/duplicate
paths and nested 7Z transport wrappers. Both declared and actual output sizes
are bounded. Worker expansion uses private temporary directories within the
existing attempt directory and its disk/time/memory limits. Invalid manifests
and archives without recognised collections fail rather than silently producing
a complete report. Original identity evidence is located by content hash through
the same wrapper for Word/diagram identity validation.

Focused validation covers:

- Native Collector TAR/TAR.GZ/TGZ acceptance and Viya's existing constraints.
- Real 7Z archive safety, manifest validation, consolidation and provenance.
- Authenticated mixed 7Z/ZIP uploads, Word generation, adding collections and
  preservation of original downloads and report versions.
- Actual Chromium selection, successive additions, drag-and-drop, removal,
  platform switching and multipart file transmission on both forms.

No schema migration, production credentials or volume change is required.
