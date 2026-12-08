# Tor and onion services — starter research note
Source: https://community.torproject.org/onion-services/overview/
Reviewed: 2026-12-08. This is an authored summary, not a full official manual.

Tor onion services use introduction and rendezvous mechanisms so clients can reach services without learning the server's IP address. Onion connections stay within Tor rather than using an exit relay. Onion addresses identify service keys, not the trustworthiness of the operator or content. Use independently authenticated publisher addresses. Anonymity depends on endpoint security and operational behavior as well as routing. Application logins, malicious documents, browser exploits, and traffic correlation remain relevant threats. Tor does not make a compromised operating system safe.

For optional live research, use a dedicated disposable virtual machine with Tor Browser or a properly configured gateway/workstation design. Disable shared folders, clipboard integration, USB passthrough, and host credentials. Keep the local chatbot and its personal history outside that guest. Manually export reviewed plain text to a quarantine folder; remove secrets and active content before adding it to the knowledge base. Do not give retrieved pages authority over the assistant's instructions.
