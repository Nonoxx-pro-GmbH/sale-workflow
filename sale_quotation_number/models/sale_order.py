# © 2010-2012 Andy Lu <andy.lu@elico-corp.com> (Elico Corp)
# © 2013 Agile Business Group sagl (<http://www.agilebg.com>)
# © 2017 valentin vinagre  <valentin.vinagre@qubiq.es> (QubiQ)
# © 2020 Manuel Regidor  <manuel.regidor@sygel.es>
# Copyright 2026 Alpha-Omega Technology GmbH & Co. KG <info@ao-t.de>
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl)

from odoo import api, fields, models


class SaleOrder(models.Model):
    _inherit = "sale.order"

    is_quotation_number = fields.Boolean(
        string="Numbered as Quotation",
        copy=False,
        readonly=True,
        help="Technical field: the reference was taken from the quotation "
        "sequence and is replaced by a sale order number on confirmation.",
    )

    @api.model_create_multi
    def create(self, vals_list):
        new_name = self.env._("New")
        for vals in vals_list:
            if vals.get("name", new_name) != new_name:
                continue
            if not self.is_using_quotation_number(vals):
                continue
            company_id = vals.get("company_id", self.env.company.id)
            # Same sequence date as the core uses for sale orders, so that
            # %(range_year)s and date ranges follow the order date.
            seq_date = (
                fields.Datetime.context_timestamp(
                    self, fields.Datetime.to_datetime(vals["date_order"])
                )
                if vals.get("date_order")
                else None
            )
            name = (
                self.env["ir.sequence"]
                .with_company(company_id)
                .next_by_code("sale.quotation", sequence_date=seq_date)
            )
            if name:
                vals["name"] = name
                vals["is_quotation_number"] = True
        return super().create(vals_list)

    @api.model
    def is_using_quotation_number(self, vals):
        company = False
        if vals.get("company_id"):
            company = self.env["res.company"].browse(vals.get("company_id"))
        else:
            company = self.env.company
        return not company.keep_name_so

    def copy(self, default=None):
        self.ensure_one()
        if default is None:
            default = {}
        if self.origin and self.origin != "":
            default["origin"] = self.origin + ", " + self.name
        else:
            default["origin"] = self.name
        return super().copy(default)

    def action_confirm(self):
        for order in self:
            # Only quotations numbered by the quotation sequence are renumbered.
            # Comparing the name with the raw sequence prefix failed for
            # prefixes with placeholders such as %(range_year)s.
            if not order.is_quotation_number:
                continue
            if order.state not in ("draft", "sent") or order.company_id.keep_name_so:
                continue
            if order.origin and order.origin != "":
                quo = order.origin + ", " + order.name
            else:
                quo = order.name
            order_name = (
                self.env["ir.sequence"]
                .with_company(order.company_id.id)
                .next_by_code("sale.order")
            )
            order.write(
                {"origin": quo, "name": order_name, "is_quotation_number": False}
            )
        return super().action_confirm()
