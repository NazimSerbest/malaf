from django.contrib import admin
from django.utils.html import format_html, format_html_join
from django.utils.safestring import mark_safe
from django.urls import reverse
from django.db import models
from django.db.models import Q
from django.contrib import messages
from django.shortcuts import redirect, render
from django.http import HttpResponse
from django.template.response import TemplateResponse
from django.urls import path
from django import forms
from django.core.paginator import Paginator
from django.contrib.admin.views.main import ChangeList
import json
import logging
import unicodedata
import tempfile
import subprocess
from django.conf import settings
from django.core.cache import cache
import re
import csv
import sys

# Increase CSV field size limit to handle large text fields
# Default limit is 131072, we'll increase it to 10MB
csv.field_size_limit(sys.maxsize)


class DynPaginationChangeList(ChangeList):
    def __init__(self, request, model, list_display, list_display_links, list_filter, date_hierarchy, search_fields, list_select_related, list_per_page, list_max_show_all, list_editable, model_admin, sortable_by, search_help_text):
        page_param = request.GET.get('_list_per_page', None)
        if page_param is not None and page_param.isdigit():
            # Override list_per_page if present in URL
            # Need to be before super call to be applied on filters
            list_per_page = int(page_param)

        super(DynPaginationChangeList, self).__init__(request, model, list_display, list_display_links, list_filter, date_hierarchy, search_fields, list_select_related, list_per_page, list_max_show_all, list_editable, model_admin, sortable_by, search_help_text)
        # Ensure formset attribute exists (should be set by parent, but just in case)
        if not hasattr(self, 'formset'):
            self.formset = None

    def get_filters_params(self, params=None):
        """
        Return all params except IGNORED_PARAMS, '_list_per_page', and 'tf'
        """
        lookup_params = super(DynPaginationChangeList, self).get_filters_params(params)
        if '_list_per_page' in lookup_params:
            del lookup_params['_list_per_page']
        if 'tf' in lookup_params:
            del lookup_params['tf']  # Remove tf to prevent Django redirect
        return lookup_params


class AdminDynPaginationMixin:
    def get_changelist(self, request, **kwargs):
        return DynPaginationChangeList
    
    def changelist_view(self, request, extra_context=None):
        """Override changelist_view to handle _list_per_page parameter"""
        
        # Change default number of per page
        page_param = request.GET.get('_list_per_page', str(self.list_per_page))
        if page_param.isdigit():
            # Dynamically set the django admin list size based on query parameter.
            self.list_per_page = int(page_param)
        
        extra_context = extra_context or {}
        # Hide main paginators when any filters are active (name_filter, tag_filter/tf, or content_text_filter)
        has_name_filters = bool(request.GET.getlist('name_filter'))
        has_tag_filters = bool(request.GET.getlist('tag_filter')) or bool(request.GET.getlist('tf'))
        has_content_text_filter = bool(request.GET.get('content_text_filter'))
        extra_context['show_main_paginator'] = not (has_name_filters or has_tag_filters or has_content_text_filter)
        
        response = super().changelist_view(request, extra_context=extra_context)
        return response
