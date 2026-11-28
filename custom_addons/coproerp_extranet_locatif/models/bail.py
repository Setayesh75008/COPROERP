from odoo import fields, models
from odoo.exceptions import UserError

from .mandat import action_acces_portail


class Bail(models.Model):
    _inherit = "coproerp.locatif.bail"

    extranet_accord_date = fields.Date(
        string="Accord du locataire pour les documents en ligne le", copy=False, tracking=True,
        help="Date de l'accord exprès du locataire à la transmission dématérialisée de ses quittances "
             "(art. 21 de la loi du 6 juillet 1989) : clause du bail ou accord écrit séparé.")
    extranet_locataire = fields.Boolean(string="Espace en ligne du locataire", copy=False, tracking=True)

    def action_donner_acces_extranet(self):
        self.ensure_one()
        if self.etat == "brouillon":
            raise UserError("Le bail doit d'abord être mis en vigueur.")
        if not self.extranet_accord_date:
            raise UserError("Indiquez la date de l'accord exprès du locataire à la transmission dématérialisée de "
                            "ses quittances (art. 21 de la loi du 6 juillet 1989). Sans cet accord, ses "
                            "quittances doivent lui être remises sur papier.")
        sans_email = self.locataires().filtered(lambda p: not p.email)
        if sans_email:
            raise UserError("Indiquez l'adresse électronique de : %s." % ", ".join(sans_email.mapped("name")))
        self.extranet_locataire = True
        return action_acces_portail(self.locataires(), "Accès à l'extranet")

    def action_retirer_acces_extranet(self):
        self.write({"extranet_locataire": False})
        return True
