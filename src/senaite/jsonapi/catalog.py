# -*- coding: utf-8 -*-
#
# This file is part of SENAITE.JSONAPI.
#
# SENAITE.JSONAPI is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free Software
# Foundation, version 2.
#
# This program is distributed in the hope that it will be useful, but WITHOUT
# ANY WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU General Public License for more
# details.
#
# You should have received a copy of the GNU General Public License along with
# this program; if not, write to the Free Software Foundation, Inc., 51
# Franklin Street, Fifth Floor, Boston, MA 02110-1301 USA.
#
# Copyright 2017-2025 by it's authors.
# Some rights reserved, see README and LICENSE.

from bika.lims import api as senaiteapi
from bika.lims.api.security import check_permission
from DateTime import DateTime
from Products.CMFCore.permissions import ManagePortal
from Products.CMFCore.permissions import View
from Products.ZCTextIndex.ZCTextIndex import ZCTextIndex
from senaite.core.api import dtime
from senaite.jsonapi import api
from senaite.jsonapi import logger
from senaite.jsonapi import request as req
from senaite.jsonapi import underscore as _
from senaite.jsonapi.interfaces import ICatalog
from senaite.jsonapi.interfaces import ICatalogQuery
from senaite.jsonapi.underscore import to_list
from zope import interface
from ZPublisher import HTTPRequest

SEARCHABLE_TEXT_INDEXES = [
    "listing_searchable_text",
    "SearchableText",
    "Title",
]


class Catalog(object):
    """Plone catalog adapter
    """
    interface.implements(ICatalog)

    def __init__(self, context, portal_type=None):
        self.context = context
        self.portal_type = portal_type

    def search(self, query):
        """search the catalog
        """
        # always extend the query with the current portal_type
        if self.portal_type:
            query["portal_type"] = self.portal_type
        else:
            # remove the portal_type from the query
            query.pop("portal_type", None)

        logger.info("Catalog query={}".format(query))
        catalog = self.get_catalog()
        if not catalog:
            brains = senaiteapi.search(query)
        else:
            brains = senaiteapi.search(query, catalog=catalog.getId())

        # if no brains found, no need to go further
        if not brains:
            return []

        # A catalog without the index for the allowed roles and users does
        # not filter the results by the permissions of the current user
        catalog = brains[0].aq_parent
        if not self.is_secured(catalog):
            brains = filter(self.is_viewable, brains)
            if not brains:
                return []

        # DateIndex only supports minute-level precision, so we must
        # post-filter results for second-level accuracy
        indexes = catalog.Indexes
        schema = catalog.schema()

        # get the DateIndex indexes we've searched against
        date_indexes = [idx.id for idx in indexes.values()
                        if query.get(idx.id) and idx.meta_type == "DateIndex"]

        # remove those for which there is no metadata column
        date_fields = [idx for idx in date_indexes if idx in schema]
        if date_fields:
            # filter the brains their date indexes are out of date range
            brains = [brain for brain in brains
                      if self.in_date_range(brain, date_fields, query)]

        # no need to do manual sort if only one brain
        if len(brains) < 2:
            return brains

        # check if the sort_on is a DateIndex
        sort_on = query.get("sort_on")
        if not sort_on:
            return brains

        index = indexes.get(sort_on, None)
        if index is None or index.meta_type != "DateIndex":
            return brains

        # check if a metadata column exists with same name
        if sort_on not in schema:
            return brains

        # sort brains by sort_on to ensure second-level accuracy
        reverse = query.get("sort_order") == "descending"
        return sorted(brains, key=lambda brain: getattr(brain, sort_on, None),
                      reverse=reverse)

    def is_secured(self, catalog):
        """Checks if the catalog returns the allowed results only

        :param catalog: Catalog tool
        :returns: True if the catalog filters its results by the permissions
            of the current user, or if the user is allowed to see them all
        """
        if "allowedRolesAndUsers" in catalog.indexes():
            return True
        return check_permission(ManagePortal, self.context)

    def is_viewable(self, brain):
        """Checks if the current user is allowed to view the object

        :param brain: Catalog brain
        :returns: True if the user has the View permission for the object
        """
        obj = senaiteapi.get_object(brain, default=None)
        if obj is None:
            return False
        return check_permission(View, obj)

    def __call__(self, query):
        return self.search(query)

    def __repr__(self):
        return "<Catalog %s>" % self.get_catalog().getId()

    def get_catalog(self, default="uid_catalog"):
        name = req.get("catalog")
        if not name:
            catalogs = []
            for portal_type in to_list(self.portal_type):
                # Get the mapped catalog for the given portal_type
                mapped_catalogs = senaiteapi.get_catalogs_for(
                    portal_type, default=default)
                # NOTE: We consider the first mapped catalog as the primary!
                if len(mapped_catalogs) > 0:
                    catalogs.append(mapped_catalogs[0])

            # multi catalog query detected -> fall back to default
            if len(set(catalogs)) > 1:
                name = default
            else:
                name = catalogs[0].getId() if len(catalogs) > 0 else default

        return senaiteapi.get_tool(name, default=default)

    def get_schema(self):
        catalog = self.get_catalog()
        return catalog.schema()

    def get_indexes(self):
        """get all indexes managed by this catalog

        TODO: Combine indexes of relevant catalogs depending on the portal_type
        which is searched for.
        """
        catalog = self.get_catalog()
        return catalog.indexes()

    def get_index(self, name):
        """get an index by name

        TODO: Combine indexes of relevant catalogs depending on the portal_type
        which is searched for.
        """
        catalog = self.get_catalog()
        index = catalog._catalog.getIndex(name)
        logger.debug("get_index={} of catalog '{}' --> {}".format(
            name, catalog.__name__, index))
        return index

    def get_searchable_text_indexes(self):
        """Returns a list of searchable text indexes
        """
        catalog = self.get_catalog()
        indexes = catalog._catalog.indexes
        searchable_text_indexes = []
        for k, v in indexes.items():
            if type(v) == ZCTextIndex:
                searchable_text_indexes.append(k)
        return searchable_text_indexes

    def to_index_value(self, value, index):
        """Convert the value for a given index
        """

        # ZPublisher records can be passed to the catalog as is.
        if isinstance(value, HTTPRequest.record):
            return value

        if isinstance(index, basestring):
            index = self.get_index(index)

        if index.id == "portal_type":
            return filter(lambda x: x, _.to_list(value))
        if index.meta_type == "DateIndex":
            return DateTime(value)
        if index.meta_type == "BooleanIndex":
            return bool(value)
        if index.meta_type == "KeywordIndex":
            return value.split(",")

        return value

    def in_date_range(self, brain, fields, query):
        """Check if brain's date metadata falls within the queried ranges

        DateIndex only stores minute-level precision, so the catalog may
        return brains that don't match at second-level. This method
        re-checks the actual metadata values for exact filtering.

        Returns False as soon as any date field is out of range.
        """
        for field in fields:
            value = getattr(brain, field, None)
            if not value:
                continue

            query_spec = query.get(field) or {}
            date_value = query_spec.get("query")
            dates = [dtime.to_DT(d) for d in senaiteapi.to_list(date_value)]
            dates = list(filter(None, dates))
            if not dates:
                continue

            date_range = query_spec.get("range", "min").lower()
            if date_range == "min:max":
                # inclusive lower bound, exclusive upper bound
                valid = min(dates) <= value < max(dates)
            elif date_range == "max":
                # exclusive upper bound
                valid = value < max(dates)
            else:
                # inclusive lower bound
                valid = value >= min(dates)
            if not valid:
                return False
        return True


class CatalogQuery(object):
    """Catalog query adapter
    """
    interface.implements(ICatalogQuery)

    def __init__(self, catalog):
        self.catalog = catalog

    def make_query(self, **kw):
        """create a query suitable for the catalog
        """
        query = kw.pop("query", {})

        query.update(self.get_request_query())
        query.update(self.get_custom_query())
        query.update(self.get_keyword_query(**kw))

        sort_on, sort_order = self.get_sort_spec()
        if sort_on and "sort_on" not in query:
            query.update({"sort_on": sort_on})
        if sort_order and "sort_order" not in query:
            query.update({"sort_order": sort_order})

        logger.info("make_query:: query={} | catalog={}".format(
            query, self.catalog))

        return query

    def get_request_query(self):
        """Checks the request for known catalog indexes and converts the values
        to fit the type of the catalog index.

        :param catalog: The catalog to build the query for
        :type catalog: ZCatalog
        :returns: Catalog query
        :rtype: dict
        """
        query = {}

        # only known indexes get observed
        indexes = self.catalog.get_indexes()

        for index in indexes:
            # Check if the request contains a parameter named like the index
            value = req.get(index)
            # No value found, continue
            if value is None:
                continue
            # Convert the found value to format understandable by the index
            index_value = self.catalog.to_index_value(value, index)
            # Conversion returned None, continue
            if index_value is None:
                continue
            # Append the found value to the query
            query[index] = index_value

        return query

    def get_custom_query(self):
        """Extracts custom query keys from the index.

        Parameters which get extracted from the request:

            `q`: Passes the value to an ZCTextIndex
            `path`: Creates a path query
            `recent_created`: Creates a date query
            `recent_modified`: Creates a date query

        :param catalog: The catalog to build the query for
        :type catalog: ZCatalog
        :returns: Catalog query
        :rtype: dict
        """
        query = {}

        # searchable text queries
        q = req.get_query()
        if q:
            # search index to use
            search_index = None
            # get all available ZCTextIndexes
            indexes = self.catalog.get_searchable_text_indexes()
            # prioritize search indexes
            for idx in SEARCHABLE_TEXT_INDEXES:
                if idx in indexes:
                    search_index = idx
                    break

            if search_index:
                # use the found search index
                query[search_index] = q
            elif len(indexes) > 0:
                # use any first found ZCTextIndex
                query[indexes[0]] = q
            else:
                logger.warn("No ZCTextIndex found in the catalog "
                            "to search for 'q=%s'" % q)

        # physical path queries
        path = req.get_path()
        if path:
            query["path"] = {'query': path, 'depth': req.get_depth()}

        # special handling for recent created/modified
        recent_created = req.get_recent_created()
        if recent_created:
            date = api.calculate_delta_date(recent_created)
            query["created"] = {'query': date, 'range': 'min'}

        recent_modified = req.get_recent_modified()
        if recent_modified:
            date = api.calculate_delta_date(recent_modified)
            query["modified"] = {'query': date, 'range': 'min'}

        created_since = req.get_created_since()
        if created_since:
            date = api.calculate_since_date(created_since)
            query["created"] = {"query": date, "range": "min"}

        modified_since = req.get_modified_since()
        if modified_since:
            date = api.calculate_since_date(modified_since)
            query["modified"] = {"query": date, "range": "min"}

        # batch UID lookup: ?uids=uid1,uid2,uid3
        # UUIDIndex only supports 'query'/'range'/'not'; omitting 'operator'
        # uses the index default (or), which unions results across all UIDs
        uids = req.get_uids()
        if uids:
            query["UID"] = {"query": uids}

        return query

    def get_keyword_query(self, **kw):
        """Generates a query from the given keywords.
        Only known indexes make it into the generated query.

        :returns: Catalog query
        :rtype: dict
        """
        query = dict()

        # Only known indexes get observed
        indexes = self.catalog.get_indexes()

        # Handle additional keyword parameters
        for k, v in kw.iteritems():
            # handle uid in keywords
            if k.lower() == "uid":
                k = "UID"
            # handle portal_type in keywords
            if k.lower() == "portal_type":
                if v:
                    v = _.to_list(v)
            if k not in indexes:
                logger.warn("Skipping unknown keyword parameter '%s=%s'" % (k, v))
                continue
            if v is None:
                logger.warn("Skip None value in kw parameter '%s=%s'" % (k, v))
                continue
            logger.debug("Adding '%s=%s' to query" % (k, v))
            query[k] = v

        return query

    def get_sort_spec(self):
        """Build sort specification
        """
        all_indexes = self.catalog.get_indexes()
        si = req.get_sort_on(allowed_indexes=all_indexes)
        so = req.get_sort_order()
        return si, so
