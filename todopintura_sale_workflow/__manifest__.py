{
    "name": "Todopintura - Sale Workflow",
    "summary": "Restricciones del flujo de venta: venta a crédito en POS, "
    "vencimiento y tarifa de venta",
    "version": "19.0.1.0.0",
    "category": "Sales",
    "author": "Xtendoo",
    "website": "https://xtendoo.es",
    "license": "LGPL-3",
    "depends": [
        "sale",
        "sale_stock",
        "todopintura_administration",
        "todopintura_extend_pos_conventional",
    ],
    "data": [
        "views/sale_order_views.xml",
        "views/sale_advance_payment_inv_views.xml",
        "views/menus.xml",
    ],
    "installable": True,
    "application": False,
    "auto_install": False,
}
