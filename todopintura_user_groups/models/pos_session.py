# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
from odoo import _, models
from odoo.exceptions import UserError


class PosSession(models.Model):
    _inherit = "pos.session"

    def action_print_session_report(self):
        """Reimprime el informe de sesión (venta diaria) de las sesiones seleccionadas."""
        if not self:
            raise UserError(_("Seleccione al menos una sesión."))
        return self.env.ref("point_of_sale.sale_details_report").report_action(self.ids)
