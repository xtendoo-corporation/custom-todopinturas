# License LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl).
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    observaciones = fields.Text(string="Observaciones", copy=False)

    def _tp_report_observations(self):
        """Añade las observaciones de la factura a las de los pedidos de origen."""
        self.ensure_one()
        texts = [super()._tp_report_observations(), (self.observaciones or "").strip()]
        return "\n\n".join(t for t in texts if t)
