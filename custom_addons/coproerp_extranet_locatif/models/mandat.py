from odoo import fields, models
from odoo.exceptions import UserError


def action_acces_portail(partners, nom):
    """Ouvre l'assistant standard d'Odoo qui crée les comptes du portail et envoie les invitations."""
    return {
        "type": "ir.actions.act_window", "name": nom, "res_model": "portal.wizard", "view_mode": "form",
        "target": "new", "context": {"active_ids": partners.ids, "active_model": "res.partner"},
    }


class MandatGestion(models.Model):
    _inherit = "coproerp.locatif.mandat"

    extranet_actif = fields.Boolean(
        string="Espace en ligne du propriétaire", tracking=True, copy=False,
        help="Le propriétaire consulte sur l'extranet ses comptes rendus de gestion, ses virements, les "
             "factures payées pour son compte et son récapitulatif des revenus fonciers.")

    def action_donner_acces_extranet(self):
        self.ensure_one()
        if self.etat == "brouillon":
            raise UserError("Inscrivez d'abord le mandat au registre.")
        if not self.proprietaire_id.email:
            raise UserError("Indiquez l'adresse électronique du propriétaire : c'est son identifiant de connexion.")
        self.extranet_actif = True
        return action_acces_portail(self.proprietaire_id, "Accès à l'extranet")

    def action_retirer_acces_extranet(self):
        self.write({"extranet_actif": False})
        return True
