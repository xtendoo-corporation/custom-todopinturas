# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
import logging

from odoo import _, fields, models

_logger = logging.getLogger(__name__)


class SaleAdvancePaymentInv(models.TransientModel):
    _inherit = "sale.advance.payment.inv"

    observaciones = fields.Text(string="Observaciones")
    tp_send_invoice = fields.Boolean(string="Enviar las facturas", default=False)

    def _create_invoices(self, sale_orders):
        """Con varios pedidos: guarda las observaciones, confirma las facturas y,
        si se ha marcado, las envía."""
        if self.count > 1:
            self._tp_deliver_orders(sale_orders)
        invoices = super()._create_invoices(sale_orders)
        if self.count <= 1 or not invoices:
            return invoices
        if self.observaciones:
            invoices.write({"observaciones": self.observaciones})
        invoices.filtered(lambda m: m.state == "draft").action_post()
        if self.tp_send_invoice:
            self._tp_send_invoices(invoices)
        return invoices

    def _tp_deliver_orders(self, sale_orders):
        """Da por entregado lo pendiente de los pedidos (cantidad pedida) para que
        la política «cantidades entregadas» no impida facturarlos."""
        pickings = sale_orders.picking_ids.filtered(
            lambda p: p.picking_type_code == "outgoing" and p.state not in ("done", "cancel")
        )
        for picking in pickings:
            if picking.state == "draft":
                picking.action_confirm()
            picking.action_assign()
            for move in picking.move_ids.filtered(lambda m: m.state not in ("done", "cancel")):
                if move.quantity < move.product_uom_qty:
                    move.quantity = move.product_uom_qty
                move.picked = True
            picking.with_context(
                skip_immediate=True, skip_backorder=True, skip_sms=True
            ).button_validate()

    def _tp_send_invoices(self, invoices):
        """El fallo de un envío no debe deshacer la facturación: se anota en la factura."""
        for invoice in invoices:
            try:
                with self.env.cr.savepoint():
                    invoice._generate_and_send(allow_fallback_pdf=True)
            except Exception as error:  # noqa: BLE001
                _logger.warning("No se pudo enviar la factura %s: %s", invoice.name, error)
                invoice.message_post(
                    body=_("No se pudo enviar la factura automáticamente: %s", str(error))
                )
