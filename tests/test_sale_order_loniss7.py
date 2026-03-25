from lxml import etree

from odoo import fields
from odoo.fields import Command
from odoo.exceptions import ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestLoniss7SaleOrder(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({"name": "Loniss7 Partner"})
        cls.employee = cls.env["hr.employee"].create({"name": "Loniss7 Employee"})

    def test_default_random_letters_on_create(self):
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "loniss7_employee_id": self.employee.id,
            }
        )
        self.assertEqual(len(order.loniss7_new_field), 10)
        self.assertTrue(order.loniss7_new_field.isalpha())

    def test_first_onchange_keeps_random_default(self):
        order = self.env["sale.order"].new(
            {
                "partner_id": self.partner.id,
                "loniss7_employee_id": self.employee.id,
            }
        )
        initial_value = order.loniss7_new_field
        order.with_context(sale_onchange_first_call=True)._onchange_loniss7_new_field_from_date_total()
        self.assertEqual(order.loniss7_new_field, initial_value)

    def test_date_change_updates_field_to_date_plus_total(self):
        order = self.env["sale.order"].new(
            {
                "partner_id": self.partner.id,
                "loniss7_employee_id": self.employee.id,
            }
        )
        order.date_order = fields.Datetime.now()
        order.with_context(sale_onchange_first_call=False)._onchange_loniss7_new_field_from_date_total()

        self.assertRegex(order.loniss7_new_field, r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2} \+ -?\d+\.\d{2}$")

    def test_new_field_rejects_value_longer_than_30(self):
        with self.assertRaises(ValidationError):
            self.env["sale.order"].create(
                {
                    "partner_id": self.partner.id,
                    "loniss7_employee_id": self.employee.id,
                    "loniss7_new_field": "x" * 31,
                }
            )

    def test_new_field_accepts_length_30(self):
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "loniss7_employee_id": self.employee.id,
                "loniss7_new_field": "x" * 30,
            }
        )
        self.assertEqual(order.loniss7_new_field, "x" * 30)

    def test_new_field_rejects_write_value_longer_than_30(self):
        order = self.env["sale.order"].create(
            {
                "partner_id": self.partner.id,
                "loniss7_employee_id": self.employee.id,
            }
        )
        with self.assertRaises(ValidationError):
            order.write({"loniss7_new_field": "x" * 31})

    def test_employee_required_on_create(self):
        with self.assertRaises(ValidationError):
            self.env["sale.order"].create(
                {
                    "partner_id": self.partner.id,
                }
            )

    def test_order_line_change_updates_new_field(self):
        product = self.env["product.product"].create(
            {
                "name": "Loniss7 Product",
                "list_price": 10.0,
            }
        )
        order = self.env["sale.order"].new(
            {
                "partner_id": self.partner.id,
                "loniss7_employee_id": self.employee.id,
            }
        )
        order.order_line = [Command.create({"product_id": product.id, "product_uom_qty": 2})]
        order.with_context(sale_onchange_first_call=False)._onchange_loniss7_new_field_from_date_total()
        self.assertRegex(order.loniss7_new_field, r"^\d{2}/\d{2}/\d{4} \d{2}:\d{2}:\d{2} \+ -?\d+\.\d{2}$")

    def test_form_view_attributes(self):
        view = self.env["sale.order"].get_view(self.env.ref("sale.view_order_form").id)
        arch = etree.fromstring(view["arch"])

        employee_fields = arch.xpath("//field[@name='loniss7_employee_id']")
        self.assertTrue(employee_fields)
        self.assertEqual(employee_fields[0].get("required"), "1")

        new_field_nodes = arch.xpath("//field[@name='loniss7_new_field']")
        self.assertTrue(new_field_nodes)
        self.assertEqual(new_field_nodes[0].get("readonly"), "state == 'sent'")
        self.assertEqual(new_field_nodes[0].get("invisible"), "state == 'sale'")
