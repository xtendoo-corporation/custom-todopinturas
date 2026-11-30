from odoo.exceptions import UserError, ValidationError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestSaleWorkflow(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner_ok = cls.env["res.partner"].create(
            {"name": "Con crédito", "pos_credit_sale_enabled": True}
        )
        cls.partner_ko = cls.env["res.partner"].create({"name": "Sin crédito"})
        cls.pricelist = cls.env["product.pricelist"].create({"name": "PL otra"})

    def test_sale_to_partner_without_credit_blocked(self):
        with self.assertRaises(ValidationError):
            self.env["sale.order"].create({"partner_id": self.partner_ko.id})
        order = self.env["sale.order"].create({"partner_id": self.partner_ok.id})
        with self.assertRaises(ValidationError):
            order.write({"partner_id": self.partner_ko.id})

    def test_child_contact_uses_commercial_partner(self):
        child = self.env["res.partner"].create(
            {"name": "Contacto", "parent_id": self.partner_ok.id, "type": "contact"}
        )
        self.assertTrue(
            self.env["sale.order"].create({"partner_id": child.id})
        )

    def test_pricelist_and_validity_locked(self):
        user = self.env["res.users"].create(
            {
                "name": "Vendedor test",
                "login": "vendedor_test_workflow",
                "group_ids": [
                    (6, 0, [self.env.ref("sales_team.group_sale_manager").id])
                ],
            }
        )
        order = (
            self.env["sale.order"]
            .create({"partner_id": self.partner_ok.id})
            .with_user(user)
        )
        with self.assertRaises(UserError):
            order.write({"pricelist_id": self.pricelist.id})
        with self.assertRaises(UserError):
            order.write({"validity_date": "2030-01-01"})
        # Reescribir el mismo valor no es un cambio
        order.write({"pricelist_id": order.pricelist_id.id})

    def test_partner_change_recomputes_pricelist(self):
        order = self.env["sale.order"].create({"partner_id": self.partner_ok.id})
        other = self.env["res.partner"].create(
            {
                "name": "Otro con crédito",
                "pos_credit_sale_enabled": True,
                "property_product_pricelist": self.pricelist.id,
            }
        )
        order.write({"partner_id": other.id})
        self.assertEqual(order.pricelist_id, self.pricelist)


@tagged("post_install", "-at_install")
class TestMultiOrderInvoicing(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        partner = cls.env["res.partner"].create(
            {"name": "Cliente facturas", "pos_credit_sale_enabled": True}
        )
        product = cls.env["product.product"].create(
            {"name": "Prod facturable", "list_price": 10, "invoice_policy": "order"}
        )
        cls.orders = cls.env["sale.order"]
        for _i in range(2):
            order = cls.env["sale.order"].create(
                {
                    "partner_id": partner.id,
                    "order_line": [
                        (0, 0, {"product_id": product.id, "product_uom_qty": 1})
                    ],
                }
            )
            order.action_confirm()
            cls.orders |= order

    def _wizard(self, orders, **values):
        return (
            self.env["sale.advance.payment.inv"]
            .with_context(active_model="sale.order", active_ids=orders.ids)
            .create(values)
        )

    def test_several_orders_post_invoices_with_observations(self):
        wizard = self._wizard(self.orders, observaciones="Entregar por la mañana")
        wizard.create_invoices()
        invoices = self.orders.invoice_ids
        self.assertTrue(invoices)
        self.assertEqual(set(invoices.mapped("state")), {"posted"})
        self.assertEqual(set(invoices.mapped("observaciones")), {"Entregar por la mañana"})
        self.assertIn("Entregar por la mañana", invoices[0]._tp_report_observations())

    def test_single_order_keeps_standard_draft(self):
        wizard = self._wizard(self.orders[:1], observaciones="No debe aplicarse")
        wizard.create_invoices()
        invoice = self.orders[:1].invoice_ids
        self.assertEqual(invoice.state, "draft")
        self.assertFalse(invoice.observaciones)

    def test_send_failure_does_not_roll_back_invoicing(self):
        wizard = self._wizard(self.orders, tp_send_invoice=True)
        wizard.create_invoices()
        self.assertEqual(set(self.orders.invoice_ids.mapped("state")), {"posted"})

    def test_pending_deliveries_are_validated_before_invoicing(self):
        partner = self.orders[:1].partner_id
        product = self.env["product.product"].create(
            {
                "name": "Prod entregable",
                "list_price": 10,
                "is_storable": True,
                "invoice_policy": "delivery",
            }
        )
        orders = self.env["sale.order"]
        for _i in range(2):
            order = self.env["sale.order"].create(
                {
                    "partner_id": partner.id,
                    "order_line": [
                        (0, 0, {"product_id": product.id, "product_uom_qty": 3})
                    ],
                }
            )
            order.action_confirm()
            orders |= order
        self.assertTrue(orders.picking_ids)
        self._wizard(orders).create_invoices()
        self.assertEqual(set(orders.picking_ids.mapped("state")), {"done"})
        self.assertEqual(set(orders.order_line.mapped("qty_delivered")), {3.0})
        self.assertEqual(set(orders.invoice_ids.mapped("state")), {"posted"})

    def test_to_invoice_menu_is_also_under_invoicing(self):
        parent = self.env.ref("todopintura_sale_workflow.menu_invoicing_to_invoice")
        self.assertEqual(parent.parent_id, self.env.ref("account.menu_finance"))
        self.assertEqual(
            {child.action.id for child in parent.child_id},
            {
                self.env.ref("sale.action_orders_to_invoice").id,
                self.env.ref("sale.action_orders_upselling").id,
            },
        )
