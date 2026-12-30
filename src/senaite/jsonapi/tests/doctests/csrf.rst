CSRF PROTECTION
---------------

Running this test from the buildout directory:

    bin/test test_doctests -t csrf

A browser sends its cookies with every request to the site, also with
those that a page on another site makes it send. So a request that changes
data and is authenticated by a session cookie must carry the CSRF token of
plone.protect, as any other request that changes data in the site. API
clients that send their credentials in a header need no token.


Test Setup
~~~~~~~~~~

Needed Imports:

    >>> import json
    >>> import transaction
    >>> import urllib
    >>> from base64 import b64encode
    >>> from bika.lims import api
    >>> from plone.app.testing import setRoles
    >>> from plone.app.testing import TEST_USER_ID
    >>> from plone.app.testing import TEST_USER_NAME
    >>> from plone.app.testing import TEST_USER_PASSWORD
    >>> from plone.testing.zope import Browser
    >>> from senaite.jsonapi import request as req
    >>> from senaite.jsonapi.pas.plugin import create_token

Functional Helpers:

    >>> def fresh_browser():
    ...     b = Browser(self.portal)
    ...     b.addHeader("Accept-Language", "en-US")
    ...     b.handleErrors = False
    ...     b.raiseHttpErrors = False
    ...     return b

    >>> def cookie_browser(username=TEST_USER_NAME,
    ...                    password=TEST_USER_PASSWORD):
    ...     # logged in with the Plone login form, without the CSRF token
    ...     b = fresh_browser()
    ...     b.open(portal_url)
    ...     b.getControl("Login Name").value = username
    ...     b.getControl("Password").value = password
    ...     b.getControl("Log in").click()
    ...     return b

    >>> def get_status(b):
    ...     return int(b.headers["Status"].split()[0])

    >>> def post(b, path, data):
    ...     url = "{}/{}".format(api_url, path)
    ...     b.post(url, urllib.urlencode(data, doseq=True))
    ...     return get_status(b)

    >>> def post_json(b, path, data):
    ...     url = "{}/{}".format(api_url, path)
    ...     b.post(url, json.dumps(data), "application/json")
    ...     return get_status(b)

    >>> def csrf_refused(b):
    ...     # a permission error is a 403 too: check the message
    ...     message = "Missing or invalid CSRF token"
    ...     return get_status(b) == 403 and message in b.contents

    >>> def get_title(b):
    ...     return str(json.loads(b.contents)["items"][0]["title"])

    >>> def get_client_titles():
    ...     transaction.begin()
    ...     return [client.Title() for client in portal.clients.objectValues()]

    >>> def is_active(uid):
    ...     transaction.begin()
    ...     return api.is_active(api.get_object_by_uid(uid))

Variables:

    >>> portal = self.portal
    >>> portal_url = portal.absolute_url()
    >>> api_url = "{}/@@API/senaite/v1".format(portal_url)
    >>> clients_path = "/".join(portal.clients.getPhysicalPath())
    >>> setRoles(portal, TEST_USER_ID, ["LabManager", "Manager"])
    >>> transaction.commit()


A session cookie with the token
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

A browser logged in with the session cookie can change data when it sends
the token in the `X-CSRF-TOKEN` header:

    >>> browser = cookie_browser()
    >>> browser.addHeader("X-CSRF-TOKEN", self.get_csrf_token())
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "Header Token", "ClientID": "HT"})
    200
    >>> get_title(browser)
    'Header Token'
    >>> client_uid = str(json.loads(browser.contents)["items"][0]["uid"])

Or in the `_authenticator` field, which is not taken for a field of the
object:

    >>> browser = cookie_browser()
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "Field Token", "ClientID": "FT",
    ...                          "_authenticator": self.get_csrf_token()})
    200
    >>> get_title(browser)
    'Field Token'


A session cookie without the token
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

Without the token, the request is refused before anything is changed:

    >>> browser = cookie_browser()
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "No Token", "ClientID": "NT"})
    403
    >>> print(browser.contents)
    {...Missing or invalid CSRF token...}
    >>> "No Token" in get_client_titles()
    False

The same for a token that is not valid:

    >>> browser = cookie_browser()
    >>> browser.addHeader("X-CSRF-TOKEN", "not-a-valid-token")
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "Bad Token", "ClientID": "BT"})
    403
    >>> "Bad Token" in get_client_titles()
    False

The token is bound to the user: the one of another user is not valid.

    >>> browser = cookie_browser("test_labmanager_0", "test_labmanager_0")
    >>> browser.addHeader("X-CSRF-TOKEN", self.get_csrf_token())
    >>> post(browser, "update/{}".format(client_uid), {"title": "Changed"})
    403
    >>> csrf_refused(browser)
    True

Every route that changes data checks the token, and changes nothing:

    >>> browser = cookie_browser()
    >>> post(browser, "update/{}".format(client_uid), {"title": "Changed"})
    403
    >>> csrf_refused(browser)
    True
    >>> post(browser, "delete/{}".format(client_uid), {})
    403
    >>> csrf_refused(browser)
    True
    >>> post(browser, "push", {"consumer": "senaite.jsonapi.tests.dummy"})
    403
    >>> csrf_refused(browser)
    True
    >>> post(browser, "partition", {"uid": client_uid})
    403
    >>> csrf_refused(browser)
    True
    >>> get_client_titles().count("Header Token")
    1
    >>> is_active(client_uid)
    True

The same for the REST verbs. They go through the WebTest app of the
browser, which shares its cookies:

    >>> url = "{}/{}".format(api_url, client_uid)
    >>> resp = browser.testapp.patch(url, {"title": "Changed"},
    ...                              expect_errors=True)
    >>> resp.status_int
    403
    >>> "Missing or invalid CSRF token" in resp.body
    True
    >>> resp = browser.testapp.put(url, {"title": "Changed"},
    ...                            expect_errors=True)
    >>> resp.status_int
    403
    >>> resp = browser.testapp.delete(url, expect_errors=True)
    >>> resp.status_int
    403
    >>> "Changed" in get_client_titles()
    False
    >>> is_active(client_uid)
    True

A request with a JSON body sends the token in the header. The
`_authenticator` key of the JSON body is not read:

    >>> browser = cookie_browser()
    >>> post_json(browser, "update", {"uid": client_uid,
    ...                               "title": "Changed",
    ...                               "_authenticator": self.get_csrf_token()})
    403
    >>> csrf_refused(browser)
    True

    >>> browser.addHeader("X-CSRF-TOKEN", self.get_csrf_token())
    >>> post_json(browser, "update", {"uid": client_uid,
    ...                               "title": "JSON Token"})
    200
    >>> get_title(browser)
    'JSON Token'

The cookie of the JSON Web Token authenticates the browser as well, so it
needs the token too:

    >>> token = create_token(TEST_USER_ID)
    >>> transaction.commit()
    >>> browser = fresh_browser()
    >>> browser.open(portal_url)
    >>> browser.cookies["token"] = token
    >>> post(browser, "update/{}".format(client_uid), {"title": "Changed"})
    403
    >>> csrf_refused(browser)
    True
    >>> "Changed" in get_client_titles()
    False

A session cookie that does not authenticate leaves the user anonymous. The
request is answered as before, not with a CSRF error:

    >>> browser = fresh_browser()
    >>> browser.open(portal_url)
    >>> browser.cookies["__ac"] = "not-a-valid-session"
    >>> post(browser, "push", {"consumer": "senaite.jsonapi.tests.dummy"})
    401
    >>> csrf_refused(browser)
    False

The login route is not checked: the client has no token before it logs in.

    >>> browser = cookie_browser()
    >>> browser.open("{}/login".format(api_url))
    >>> get_status(browser)
    200


The session cookie is the one the PAS plugins of the site use:

    >>> sorted(req.get_session_cookie_names())
    ['__ac', 'token']
    >>> session = portal.acl_users.session
    >>> session.cookie_name = "__senaite"
    >>> sorted(req.get_session_cookie_names())
    ['__ac', '__senaite', 'token']
    >>> session.cookie_name = "__ac"
    >>> transaction.abort()


API clients
~~~~~~~~~~~

A request with Basic auth and no session cookie needs no token:

    >>> creds = b64encode("{}:{}".format(TEST_USER_NAME, TEST_USER_PASSWORD))
    >>> browser = fresh_browser()
    >>> browser.addHeader("Authorization", "Basic {}".format(creds))
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "Basic Auth", "ClientID": "BA"})
    200
    >>> get_title(browser)
    'Basic Auth'

Nor does a request with the JSON Web Token in a header, even when the
browser has a session cookie, because a page on another site cannot make a
browser send a header:

    >>> browser = cookie_browser()
    >>> browser.addHeader("Authorization", "Bearer {}".format(token))
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "Bearer Token", "ClientID": "BB"})
    200
    >>> get_title(browser)
    'Bearer Token'

    >>> browser = cookie_browser()
    >>> browser.addHeader("X-JWT-Auth-Token", token.encode("ascii"))
    >>> post(browser, "create", {"portal_type": "Client",
    ...                          "parent_path": clients_path,
    ...                          "title": "Fallback Token", "ClientID": "FB"})
    200
    >>> get_title(browser)
    'Fallback Token'
