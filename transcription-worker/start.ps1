# Fail closed: default Compose is not a standalone GPU worker layout.
Write-Error "Standalone GPU deployment is deferred. Read QUICK_START.md for configuration and shared-storage prerequisites. No services were started."
exit 1
