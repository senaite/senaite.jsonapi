CATALOG SECURITY
----------------

A search returns the objects the user is allowed to view only, also when it
runs against a catalog that does not filter its results by the permissions of
the user, like the `uid_catalog`.

Running this test from the buildout directory:

    bin/test test_doctests -t catalog_security


Test Setup
~~~~~~~~~~

Needed Imports:

    >>> import json
    >>> import transaction
    >>> from base64 import b64encode
    >>> from DateTime import DateTime
    >>> from bika.lims import api
    >>> from bika.lims.utils.analysisrequest import create_analysisrequest
    >>> from plone.app.testing import logout
    >>> from plone.app.testing import setRoles
    >>> from plone.app.testing import TEST_USER_ID
    >>> from plone.testing.zope import Browser
    >>> from senaite.jsonapi.dataproviders import AnalysisDataProvider

Functional Helpers:

    >>> def get_browser(userid=None):
    ...     browser = Browser(self.portal)
    ...     browser.handleErrors = False
    ...     if userid:
    ...         creds = b64encode("{}:{}".format(userid, userid))
    ...         browser.addHeader("Authorization", "Basic {}".format(creds))
    ...     return browser

    >>> def search(query, userid=None):
    ...     browser = get_browser(userid)
    ...     browser.open("{}/search?{}".format(api_url, query))
    ...     return json.loads(browser.contents)

Variables:

    >>> portal = self.portal
    >>> request = self.request
    >>> api_url = "{}/@@API/senaite/v1".format(portal.absolute_url())
    >>> setup = portal.setup
    >>> bika_setup = portal.bika_setup
    >>> setRoles(portal, TEST_USER_ID, ["LabManager", "Manager"])


Create test data
~~~~~~~~~~~~~~~~

A sample of a client with one analysis:

    >>> client = api.create(portal.clients, "Client", Name="Happy Hills",
    ...                     ClientID="HH")
    >>> contact = api.create(client, "Contact", Firstname="Rita",
    ...                      Surname="Mohale")
    >>> sampletype = api.create(setup.sampletypes, "SampleType",
    ...                         title="Water", Prefix="W")
    >>> category = api.create(setup.analysiscategories, "AnalysisCategory",
    ...                       title="Metals")
    >>> service = api.create(bika_setup.bika_analysisservices,
    ...                      "AnalysisService", title="Copper", Keyword="Cu",
    ...                      Category=category)
    >>> values = {
    ...     "Client": api.get_uid(client),
    ...     "Contact": api.get_uid(contact),
    ...     "DateSampled": DateTime().strftime("%Y-%m-%d"),
    ...     "SampleType": api.get_uid(sampletype)}
    >>> sample = create_analysisrequest(client, request, values,
    ...                                 [api.get_uid(service)])
    >>> sample_uid = api.get_uid(sample)
    >>> analysis = sample.getAnalyses(full_objects=True)[0]

A user that belongs neither to the laboratory nor to the client:

    >>> user = portal.acl_users.userFolderAddUser(
    ...     "stranger", "stranger", ["Member"], [])
    >>> transaction.commit()


Searches in the UID catalog
~~~~~~~~~~~~~~~~~~~~~~~~~~~

The catalog can be chosen with the `catalog` parameter. A lab manager finds
the sample in the UID catalog:

    >>> query = "catalog=uid_catalog&portal_type=AnalysisRequest"
    >>> search(query, userid="test_labmanager_0")["count"]
    1

A lab clerk as well:

    >>> search(query, userid="test_labclerk_0")["count"]
    1

A user that is not allowed to view the sample does not find it:

    >>> search(query, userid="stranger")["count"]
    0

The same goes for a request without login:

    >>> search(query)["count"]
    0

    >>> search("catalog=uid_catalog&portal_type=Analysis")["count"]
    0

    >>> search("catalog=uid_catalog&portal_type=Contact")["count"]
    0

The UID catalog is also the default for a search without a portal type:

    >>> search("UID={}".format(sample_uid), userid="test_labclerk_0")["count"]
    1

    >>> search("UID={}".format(sample_uid), userid="stranger")["count"]
    0

    >>> search("UID={}".format(sample_uid))["count"]
    0


The result of an analysis
~~~~~~~~~~~~~~~~~~~~~~~~~

The formatted result is only part of the data of an analysis for a user that
is allowed to view results:

    >>> provider = AnalysisDataProvider(analysis)
    >>> sorted(provider.to_dict().keys())
    ['getFormattedResult', 'isRetest']

    >>> logout()
    >>> sorted(provider.to_dict().keys())
    ['isRetest']
