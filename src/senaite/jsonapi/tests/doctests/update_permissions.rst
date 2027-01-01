UPDATE PERMISSIONS
------------------

Running this test from the buildout directory:

    bin/test test_doctests -t update_permissions

The update route only updates objects the current user is allowed to view.
The permissions of the fields alone are not enough: a role can hold them for
the whole site.


Test Setup
~~~~~~~~~~

Needed Imports:

    >>> import json
    >>> import transaction
    >>> from base64 import b64encode
    >>> from DateTime import DateTime
    >>> from bika.lims import api
    >>> from bika.lims.utils.analysisrequest import create_analysisrequest
    >>> from bika.lims.workflow import doActionFor as do_action_for
    >>> from plone import api as ploneapi
    >>> from plone.app.testing import setRoles
    >>> from plone.app.testing import TEST_USER_ID
    >>> from plone.app.testing import TEST_USER_NAME
    >>> from plone.app.testing import TEST_USER_PASSWORD
    >>> from plone.testing.zope import Browser

Functional Helpers:

    >>> def as_user(username, password=TEST_USER_PASSWORD):
    ...     b = Browser(self.portal)
    ...     b.addHeader("Accept-Language", "en-US")
    ...     b.handleErrors = False
    ...     b.raiseHttpErrors = False
    ...     creds = b64encode("{}:{}".format(username, password))
    ...     b.addHeader("Authorization", "Basic {}".format(creds))
    ...     return b

    >>> def update(b, data):
    ...     url = "{}/update".format(api_url)
    ...     b.post(url, json.dumps(data), "application/json")
    ...     return int(b.headers["Status"].split()[0])

    >>> def new_client(name, client_id):
    ...     client = api.create(portal.clients, "Client",
    ...                         Name=name, ClientID=client_id)
    ...     contact = api.create(client, "Contact",
    ...                          Firstname=name, Surname="Contact")
    ...     user = ploneapi.user.create(
    ...         email="{}@example.com".format(client_id.lower()),
    ...         username="user-{}".format(client_id.lower()),
    ...         password=TEST_USER_PASSWORD)
    ...     contact.setUser(user)
    ...     return client, contact

    >>> def new_sample(client, contact):
    ...     values = {
    ...         "Client": client.UID(),
    ...         "Contact": contact.UID(),
    ...         "DateSampled": DateTime().strftime("%Y-%m-%d"),
    ...         "SampleType": sampletype.UID(),
    ...     }
    ...     sample = create_analysisrequest(
    ...         client, self.request, values, [service.UID()])
    ...     do_action_for(sample, "receive")
    ...     return sample

    >>> def get_client_sample_id(sample):
    ...     transaction.begin()
    ...     return sample.getClientSampleID()

Variables:

    >>> portal = self.portal
    >>> api_url = "{}/@@API/senaite/v1".format(portal.absolute_url())
    >>> setup = portal.setup
    >>> bika_setup = portal.bika_setup
    >>> setRoles(portal, TEST_USER_ID, ["LabManager", "Manager"])

Setup objects:

    >>> sampletype = api.create(setup.sampletypes, "SampleType",
    ...     Prefix="water", MinimumVolume="100 ml")
    >>> category = api.create(setup.analysiscategories, "AnalysisCategory",
    ...     title="Water")
    >>> service = api.create(bika_setup.bika_analysisservices,
    ...     "AnalysisService", title="PH", Category=category, Keyword="PH")

Two clients, each with a contact that is linked to a user, and a sample:

    >>> client_a, contact_a = new_client("Alpha", "A")
    >>> client_b, contact_b = new_client("Beta", "B")
    >>> sample_a = new_sample(client_a, contact_a)
    >>> sample_b = new_sample(client_b, contact_b)
    >>> uid_sample_a = api.get_uid(sample_a)
    >>> uid_sample_b = api.get_uid(sample_b)
    >>> transaction.commit()


Update the sample of another client
~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~

The user of the first client cannot view the sample of the second client, so
the update is refused, and the answer does not give away where the sample is:

    >>> browser = as_user("user-a")
    >>> update(browser, {"uid": uid_sample_b, "ClientSampleID": "changed"})
    403

    >>> "Update is not allowed" in browser.contents
    True

    >>> api.get_id(sample_b) in browser.contents
    False

    >>> get_client_sample_id(sample_b)
    ''

By its path the sample is not reached at all:

    >>> update(browser, {"path": api.get_path(sample_b),
    ...                  "ClientSampleID": "changed"})
    401

    >>> get_client_sample_id(sample_b)
    ''


Update the own sample
~~~~~~~~~~~~~~~~~~~~~

The user of the first client updates the own sample:

    >>> update(browser, {"uid": uid_sample_a, "ClientSampleID": "own"})
    200

    >>> get_client_sample_id(sample_a)
    'own'

A lab manager updates the sample of the second client:

    >>> browser = as_user(TEST_USER_NAME)
    >>> update(browser, {"uid": uid_sample_b, "ClientSampleID": "lab"})
    200

    >>> get_client_sample_id(sample_b)
    'lab'
