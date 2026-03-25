import random
import string

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError
from odoo.tools.misc import format_datetime


LONISS7_NEW_FIELD_MAX_LEN = 30


def _random_letters(length=10):
    return "".join(random.choice(string.ascii_letters) for _ in range(length))


class SaleOrder(models.Model):
    _inherit = "sale.order"

    _sql_constraints = [
        (
            "loniss7_new_field_max_len_sql",
            f"CHECK (char_length(coalesce(loniss7_new_field, '')) <= {LONISS7_NEW_FIELD_MAX_LEN})",
            "Длина текста должна быть меньше 30 символов!",
        )
    ]

    loniss7_employee_id = fields.Many2one(
        "hr.employee",
        string="Ответственный за выдачу товара",
        domain="[('active', '=', True), '|', ('company_id', '=', False), ('company_id', 'in', allowed_company_ids)]",
    )
    loniss7_new_field = fields.Char(
        string="New Field",
        default=lambda self: _random_letters(10),
    )

    def _get_loniss7_date_total_text(self):
        self.ensure_one()
        date_value = self.date_order or fields.Datetime.now()
        date_text = format_datetime(
            self.env,
            date_value,
            tz=self.env.user.tz or "UTC",
            dt_format="dd/MM/yyyy HH:mm:ss",
        )
        return f"{date_text} + {self.amount_total:.2f}"

    @api.model
    def _get_loniss7_new_field_length_message(self):
        return _("Длина текста должна быть меньше 30 символов!")

    @api.model
    def _validate_loniss7_new_field_length(self, value):
        if value and len(value) > LONISS7_NEW_FIELD_MAX_LEN:
            raise ValidationError(self._get_loniss7_new_field_length_message())

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if "loniss7_new_field" in vals:
                self._validate_loniss7_new_field_length(vals.get("loniss7_new_field"))
        return super().create(vals_list)

    def write(self, vals):
        if "loniss7_new_field" in vals:
            self._validate_loniss7_new_field_length(vals.get("loniss7_new_field"))
        return super().write(vals)

    @api.onchange("order_line", "date_order")
    def _onchange_loniss7_new_field_from_date_total(self):
        if self.env.context.get("sale_onchange_first_call"):
            return
        for order in self:
            order.loniss7_new_field = order._get_loniss7_date_total_text()

    @api.onchange("loniss7_new_field")
    def _onchange_loniss7_new_field_length(self):
        for order in self:
            if order.loniss7_new_field and len(order.loniss7_new_field) > LONISS7_NEW_FIELD_MAX_LEN:
                return {
                    "warning": {
                        "title": _("Ошибка"),
                        "message": order._get_loniss7_new_field_length_message(),
                    }
                }
        return {}

    @api.constrains("loniss7_new_field")
    def _check_loniss7_new_field_length(self):
        for order in self:
            if order.loniss7_new_field and len(order.loniss7_new_field) > LONISS7_NEW_FIELD_MAX_LEN:
                raise ValidationError(order._get_loniss7_new_field_length_message())

    @api.constrains("loniss7_employee_id", "state")
    def _check_loniss7_employee_required(self):
        for order in self:
            if order.state in ("draft", "sent", "sale") and not order.loniss7_employee_id:
                raise ValidationError(_("Поле 'Ответственный за выдачу товара' обязательно для заполнения."))
