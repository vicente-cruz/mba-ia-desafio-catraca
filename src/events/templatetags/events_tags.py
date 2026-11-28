from django import template

from common.formatting import format_brl

register = template.Library()
register.filter("brl", format_brl)
