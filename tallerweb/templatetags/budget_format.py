from django import template

from tallerweb.budgets import format_money

register = template.Library()


@register.filter
def ars(value):
    """Money as printed on the budget PDF, e.g. «ARS 35.000,00»."""
    if value is None or value == "":
        return "—"
    return format_money(value)
