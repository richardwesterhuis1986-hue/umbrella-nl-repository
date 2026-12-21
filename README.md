# Project Nova

Kodi video add-on focused on MDBList lists, TMDb metadata/artwork, Real-Debrid playback and CocoScrapers source discovery.

## Version 0.2.1 development status

The repository contains the Kodi plugin shell, navigation, settings, logging and an initial MDBList API client. MDBList list retrieval is implemented in a separate module with offset paging, duplicate suppression, bounded page count, request timeouts and rate-limit error reporting.

## Configure MDBList

Open Project Nova settings in Kodi and enter your MDBList username and personal API key. Create the key in MDBList Preferences → API. Never publish your key or commit it to Git.

## Pagination and API usage

The current list-item client uses documented `limit` and `offset` paging. It checks the `X-Has-More` response header when supplied and continues until the response is exhausted. Requests use connection/read timeouts. HTTP 429 responses are surfaced with the server's `Retry-After` delay.

The client currently keeps results in memory for the lifetime of a Kodi plugin invocation. Persistent caching and cursor support are follow-up work after validating the exact response format of the selected list endpoints.

## Credentials

API keys are stored only in Kodi add-on settings and are never included in the repository.