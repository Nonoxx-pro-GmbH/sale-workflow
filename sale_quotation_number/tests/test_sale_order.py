# Copyright 2018 Simone Rubino - Agile Business Group
# Copyright 2026 Alpha-Omega Technology GmbH & Co. KG <info@ao-t.de>
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).

from datetime import date

from odoo.exceptions import UserError
from odoo.fields import Domain

from odoo.addons.base.tests.common import BaseCommon


class TestSaleOrder(BaseCommon):
    # Since 20.0 BaseCommon runs the test methods as a test user; the flow is
    # tested with salesman rights, configuration changes are done with sudo().
    _test_user_groups = ("sales_team.group_sale_salesman_all_leads",)

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.sale_order_model = cls.env["sale.order"]
        company = cls.env.company
        company.keep_name_so = False
        cls.company1 = cls.env["res.company"].create(
            {"name": "Test Company 1", "keep_name_so": False}
        )
        cls._test_user.company_ids += cls.company1
        cls.order_company1 = cls.env["sale.order"].create(
            {
                "partner_id": cls.partner.id,
                "company_id": cls.company1.id,
            }
        )

    def _get_sequence(self, code, company):
        return (
            self.env["ir.sequence"]
            .sudo()
            .search(
                Domain("code", "=", code)
                & Domain("company_id", "in", [company.id, False]),
                limit=1,
            )
        )

    def test_enumeration(self):
        order1 = self.sale_order_model.create({"partner_id": self.partner.id})
        quotation1_name = order1.name
        order2 = self.sale_order_model.create({"partner_id": self.partner.id})
        quotation2_name = order2.name

        self.assertRegex(quotation1_name, "SQ")
        self.assertRegex(quotation2_name, "SQ")
        self.assertTrue(order1.is_quotation_number)
        self.assertLess(int(quotation1_name[2:]), int(quotation2_name[2:]))

        order2.action_confirm()
        order1.action_confirm()

        self.assertRegex(order1.name, "S")
        self.assertNotRegex(order1.name, "SQ")
        self.assertFalse(order1.is_quotation_number)
        self.assertEqual(order1.origin, quotation1_name)

        self.assertRegex(order2.name, "S")
        self.assertEqual(order2.origin, quotation2_name)
        self.assertLess(int(order2.name[1:]), int(order1.name[1:]))

    def test_with_origin(self):
        origin = "origin"
        order1 = self.sale_order_model.create(
            {"origin": origin, "partner_id": self.partner.id}
        )
        quotation1_name = order1.name
        order1.action_confirm()

        self.assertRegex(order1.name, "S")
        self.assertEqual(order1.origin, f"{origin}, {quotation1_name}")

    def test_copy_no_origin(self):
        order1 = self.sale_order_model.create({"partner_id": self.partner.id})
        order_copy = order1.copy()

        self.assertEqual(order1.name, order_copy.origin)
        self.assertTrue(order_copy.is_quotation_number)

    def test_copy_with_origin(self):
        origin = "origin"
        order1 = self.sale_order_model.create(
            {"origin": origin, "partner_id": self.partner.id}
        )
        order_copy = order1.copy()

        self.assertEqual(f"{origin}, {order1.name}", order_copy.origin)

    def test_copy_confirmed_order(self):
        order = self.sale_order_model.create({"partner_id": self.partner.id})
        order.action_confirm()
        order_copy = order.copy()
        self.assertRegex(order_copy.name, "SQ")
        self.assertTrue(order_copy.is_quotation_number)

    def test_error_confirmation_sequence(self):
        order = self.sale_order_model.create(
            {"partner_id": self.partner.id, "state": "sale"}
        )
        # An exception is forced
        sequence_id = self._get_sequence("sale.order", order.company_id)
        next_name = sequence_id.get_next_char(sequence_id.number_next_actual)
        with self.assertRaises(UserError):
            order.action_confirm()
        order.update({"state": "draft"})
        # Now the SQ can be confirmed
        order.action_confirm()
        self.assertEqual(next_name, order.name)

    def test_sequence_assignment(self):
        sequence_id = self._get_sequence("sale.order", self.company1)
        next_name = sequence_id.get_next_char(sequence_id.number_next_actual)
        self.order_company1.action_confirm()
        self.assertEqual(next_name, self.order_company1.name)

    def test_create_with_specific_name(self):
        order = self.sale_order_model.create(
            {"name": "CustomName", "partner_id": self.partner.id}
        )
        self.assertEqual(order.name, "CustomName")
        self.assertFalse(order.is_quotation_number)
        order.action_confirm()
        self.assertEqual(order.name, "CustomName")

    def test_keep_name_so(self):
        self.env.company.sudo().keep_name_so = True
        order = self.sale_order_model.create({"partner_id": self.partner.id})
        self.assertNotRegex(order.name, "SQ")
        self.assertFalse(order.is_quotation_number)
        name = order.name
        order.action_confirm()
        self.assertEqual(order.name, name)

    def test_prefix_with_placeholders(self):
        """Prefixes with placeholders must not prevent the renumbering."""
        quotation_seq = self._get_sequence("sale.quotation", self.env.company)
        order_seq = self._get_sequence("sale.order", self.env.company)
        quotation_seq.write(
            {"prefix": "NX%(range_year)sAG", "padding": 4, "use_date_range": True}
        )
        order_seq.write(
            {"prefix": "NX%(range_year)sAT", "padding": 4, "use_date_range": True}
        )
        self.env["ir.sequence.date_range"].sudo().create(
            [
                {
                    "sequence_id": seq.id,
                    "date_from": date(2027, 1, 1),
                    "date_to": date(2027, 12, 31),
                    "number_next_actual": 1000,
                }
                for seq in (quotation_seq, order_seq)
            ]
        )
        order = self.sale_order_model.create(
            {"partner_id": self.partner.id, "date_order": "2027-03-15 10:00:00"}
        )
        self.assertEqual(order.name, "NX2027AG1000")
        order.action_confirm()
        self.assertTrue(order.name.startswith("NX"))
        self.assertIn("AT", order.name)
        self.assertEqual(order.origin, "NX2027AG1000")
        self.assertFalse(order.is_quotation_number)

    def test_confirm_multiple_orders(self):
        """Confirming several quotations at once renumbers each of them."""
        orders = self.sale_order_model.create(
            [{"partner_id": self.partner.id} for _i in range(3)]
        )
        quotation_names = orders.mapped("name")
        orders.action_confirm()
        self.assertEqual(orders.mapped("origin"), quotation_names)
        self.assertFalse(any(orders.mapped("is_quotation_number")))
        self.assertEqual(len(set(orders.mapped("name"))), 3)
        for order in orders:
            self.assertNotRegex(order.name, "SQ")
