"""Pages de l'extranet de la gestion locative (/extranet/location…).

Sécurité : les utilisateurs du portail n'ont aucun droit sur les modèles de la
gestion locative. Chaque page part donc des mandats et des baux de la personne
connectée (elle-même et, pour le contact d'une société, la société), lus avec
``sudo()`` mais toujours filtrés sur ces mandats et ces baux. Un document qui
n'en relève pas répond « page introuvable », sans rien révéler de son existence.
"""

from datetime import date

from odoo import fields, http
from odoo.http import request

from odoo.addons.coproerp_extranet.controllers.main import ExtranetPortal, fmt_date, fmt_eur, label
from odoo.addons.coproerp_locatif_reversement.models.depense import CATEGORIES

RACINE = "/extranet/location"


class ExtranetLocatif(ExtranetPortal):

    # ==================================================================
    # Ce que la personne connectée peut voir
    # ==================================================================
    def _loc_mandats(self):
        return request.env["coproerp.locatif.mandat"].sudo().search([
            ("proprietaire_id", "in", self._ext_personnes().ids), ("etat", "!=", "brouillon"),
            ("extranet_actif", "=", True)])

    def _loc_baux(self):
        """Baux dont la personne est locataire ou colocataire, ouverts sur l'extranet."""
        personnes = self._ext_personnes()
        return request.env["coproerp.locatif.bail"].sudo().search([
            ("etat", "!=", "brouillon"), ("extranet_locataire", "=", True),
            "|", ("locataire_id", "in", personnes.ids), ("locataire_ids", "in", personnes.ids)],
            order="date_debut desc")

    def _loc_acces(self):
        return bool(self._loc_mandats() or self._loc_baux())

    def _loc_values(self, page, **kw):
        mandats = self._loc_mandats()
        baux = self._loc_baux()
        values = {
            "page_name": "extranet",
            "no_breadcrumbs": True,
            "ext_page": page,
            "partner": self._ext_partner(),
            "mandats": mandats,
            "proprietaires": mandats.proprietaire_id,
            "baux": baux,
            "est_bailleur": bool(mandats),
            "est_locataire": bool(baux),
            "a_copro": bool(self._ext_coproprietes()),
            "fmt_eur": fmt_eur,
            "fmt_date": fmt_date,
            "label": label,
            "today": fields.Date.context_today(request.env.user),
            "message": False,
        }
        values.update(kw)
        return values

    def _loc_render(self, template, page, besoin=None, **kw):
        values = self._loc_values(page, **kw)
        if not (values["est_bailleur"] or values["est_locataire"]):
            return request.render("coproerp_extranet_locatif.page_locatif_sans_acces", values)
        if besoin == "bailleur" and not values["est_bailleur"] or besoin == "locataire" and not values["est_locataire"]:
            return request.redirect(RACINE)
        return request.render(template, values)

    def _loc_pdf(self, report_ref, records, nom, data=None):
        contenu, format_ = request.env["ir.actions.report"].sudo()._render_qweb_pdf(
            report_ref, records.ids, data=data)
        extension, mime = (".pdf", "application/pdf") if format_ == "pdf" else (".html", "text/html; charset=utf-8")
        return request.make_response(contenu, headers=[
            ("Content-Type", mime), ("Content-Length", len(contenu)),
            ("Content-Disposition", http.content_disposition(nom.replace("/", "-") + extension)),
        ])

    # ==================================================================
    # Aiguillage : un bailleur ou un locataire sans lot en copropriété
    # arrive directement sur son espace de gestion locative
    # ==================================================================
    @http.route()
    def home(self, **kw):
        if request.env.user._is_portal() and not self._ext_coproprietes() and self._loc_acces():
            return request.redirect(RACINE)
        return super().home(**kw)

    @http.route()
    def extranet_tableau_de_bord(self, **kw):
        if not self._ext_coproprietes() and self._loc_acces():
            return request.redirect(RACINE)
        return super().extranet_tableau_de_bord(**kw)

    def _ext_values(self, page, **kw):
        values = super()._ext_values(page, **kw)
        values["locatif_acces"] = self._loc_acces()
        return values

    # ==================================================================
    # Tableau de bord
    # ==================================================================
    @http.route([RACINE], type="http", auth="user", website=True)
    def location_tableau(self, **kw):
        Mandat = request.env["coproerp.locatif.mandat"].sudo()
        mandats = self._loc_mandats()
        situations = [(p, Mandat.situation_proprietaire(p)) for p in mandats.proprietaire_id]
        dernier_crg = request.env["coproerp.locatif.compte_rendu"].sudo().search(
            [("mandat_id", "in", mandats.ids), ("etat", "=", "valide")], order="date_fin desc", limit=1)
        dernier_virement = request.env["coproerp.locatif.reversement"].sudo().search(
            [("mandat_id", "in", mandats.ids), ("type_reversement", "=", "proprietaire"), ("etat", "=", "valide")],
            order="date desc", limit=1)
        baux = self._loc_baux()
        aujourdhui = fields.Date.context_today(request.env.user)
        prochains = request.env["coproerp.locatif.echeance"].sudo().search(
            [("bail_id", "in", baux.filtered(lambda b: b.etat == "en_cours").ids), ("annulee", "=", False),
             ("etat", "in", ("emise", "partielle"))], order="date_echeance")
        derniere_quittance = request.env["coproerp.locatif.echeance"].sudo().search(
            [("bail_id", "in", baux.ids), ("etat", "=", "payee"), ("type_echeance", "=", "loyer")],
            order="date_echeance desc", limit=1)
        return self._loc_render(
            "coproerp_extranet_locatif.page_locatif_tableau", "loc_tableau",
            situations=situations, dernier_crg=dernier_crg, dernier_virement=dernier_virement,
            reste_du=round(sum(b.solde for b in baux), 2), prochain_avis=prochains[:1],
            derniere_quittance=derniere_quittance, aujourdhui=aujourdhui)

    # ==================================================================
    # Espace du propriétaire bailleur
    # ==================================================================
    @http.route([RACINE + "/biens"], type="http", auth="user", website=True)
    def location_biens(self, **kw):
        return self._loc_render("coproerp_extranet_locatif.page_locatif_biens", "loc_biens", besoin="bailleur")

    @http.route([RACINE + "/comptes-rendus"], type="http", auth="user", website=True)
    def location_comptes_rendus(self, **kw):
        crgs = request.env["coproerp.locatif.compte_rendu"].sudo().search(
            [("mandat_id", "in", self._loc_mandats().ids), ("etat", "=", "valide")], order="date_fin desc")
        return self._loc_render("coproerp_extranet_locatif.page_locatif_comptes_rendus", "loc_crg",
                                besoin="bailleur", crgs=crgs)

    @http.route([RACINE + "/compte-rendu/<int:crg_id>"], type="http", auth="user", website=True)
    def location_compte_rendu_pdf(self, crg_id, **kw):
        crg = request.env["coproerp.locatif.compte_rendu"].sudo().search(
            [("id", "=", crg_id), ("mandat_id", "in", self._loc_mandats().ids), ("etat", "=", "valide")])
        if not crg:
            raise request.not_found()
        return self._loc_pdf("coproerp_locatif_reversement.report_compte_rendu", crg,
                             "Compte rendu %s" % crg.name)

    @http.route([RACINE + "/virements"], type="http", auth="user", website=True)
    def location_virements(self, **kw):
        virements = request.env["coproerp.locatif.reversement"].sudo().search(
            [("mandat_id", "in", self._loc_mandats().ids), ("type_reversement", "=", "proprietaire"),
             ("etat", "=", "valide")], order="date desc, id desc")
        return self._loc_render("coproerp_extranet_locatif.page_locatif_virements", "loc_virements",
                                besoin="bailleur", virements=virements,
                                iban_masque=lambda iban: ("•••• " + iban.replace(" ", "")[-4:]) if iban else "")

    @http.route([RACINE + "/factures"], type="http", auth="user", website=True)
    def location_factures(self, **kw):
        factures = request.env["coproerp.locatif.depense"].sudo().search(
            [("mandat_id", "in", self._loc_mandats().ids), ("etat", "=", "payee")],
            order="date_paiement desc, id desc")
        return self._loc_render("coproerp_extranet_locatif.page_locatif_factures", "loc_factures",
                                besoin="bailleur", factures=factures, natures=dict(CATEGORIES))

    @http.route([RACINE + "/facture/<int:depense_id>"], type="http", auth="user", website=True)
    def location_facture_piece(self, depense_id, **kw):
        facture = request.env["coproerp.locatif.depense"].sudo().search(
            [("id", "=", depense_id), ("mandat_id", "in", self._loc_mandats().ids), ("etat", "=", "payee")])
        if not facture or not facture.piece:
            raise request.not_found()
        stream = request.env["ir.binary"]._get_stream_from(
            facture, "piece", filename=facture.piece_nom or "%s.pdf" % facture.name.replace("/", "-"))
        return stream.get_response(as_attachment=True)

    def _loc_annees(self):
        mandats = self._loc_mandats()
        if not mandats:
            return []
        premiere = min(mandats.mapped("date_effet")).year
        return list(range(fields.Date.context_today(request.env.user).year, premiere - 1, -1))

    @http.route([RACINE + "/revenus-fonciers"], type="http", auth="user", website=True)
    def location_revenus_fonciers(self, **kw):
        return self._loc_render("coproerp_extranet_locatif.page_locatif_revenus", "loc_revenus",
                                besoin="bailleur", annees=self._loc_annees())

    @http.route([RACINE + "/revenus-fonciers/<int:annee>"], type="http", auth="user", website=True)
    def location_revenus_fonciers_pdf(self, annee, **kw):
        proprietaires = self._loc_mandats().proprietaire_id
        if not proprietaires or annee not in self._loc_annees():
            raise request.not_found()
        return self._loc_pdf("coproerp_locatif_reversement.report_recap_fiscal", proprietaires,
                             "Revenus fonciers %s" % annee, data={"annee": annee, "proprietaire_ids": proprietaires.ids})

    # ==================================================================
    # Espace du locataire
    # ==================================================================
    @http.route([RACINE + "/loyers"], type="http", auth="user", website=True)
    def location_loyers(self, **kw):
        baux = self._loc_baux()
        avis = request.env["coproerp.locatif.echeance"].sudo().search(
            [("bail_id", "in", baux.ids), ("annulee", "=", False)], order="date_echeance desc, id desc")
        dossier = request.env["coproerp.locatif.mandat"].sudo().dossier_mandants()
        return self._loc_render("coproerp_extranet_locatif.page_locatif_loyers", "loc_loyers", besoin="locataire",
                                avis=avis, dossier=dossier, reste_du=round(sum(b.solde for b in baux), 2))

    def _loc_avis(self, echeance_id, payee=False):
        domaine = [("id", "=", echeance_id), ("bail_id", "in", self._loc_baux().ids), ("annulee", "=", False)]
        if payee:
            domaine.append(("etat", "=", "payee"))
        avis = request.env["coproerp.locatif.echeance"].sudo().search(domaine)
        if not avis:
            raise request.not_found()
        return avis

    @http.route([RACINE + "/avis/<int:echeance_id>"], type="http", auth="user", website=True)
    def location_avis_pdf(self, echeance_id, **kw):
        avis = self._loc_avis(echeance_id)
        return self._loc_pdf("coproerp_locatif.report_avis_echeance", avis, "Avis %s" % avis.name)

    @http.route([RACINE + "/quittance/<int:echeance_id>"], type="http", auth="user", website=True)
    def location_quittance_pdf(self, echeance_id, **kw):
        # Une quittance n'existe que pour une échéance entièrement payée (art. 21 de la loi de 1989).
        avis = self._loc_avis(echeance_id, payee=True)
        return self._loc_pdf("coproerp_locatif.report_quittance", avis, "Quittance %s" % avis.name)

    def _loc_documents(self, baux):
        """Documents du bail publiés au locataire : (type, enregistrement, libellé, date)."""
        env = request.env
        documents = []
        for edl in env["coproerp.locatif.etat_lieux"].sudo().search(
                [("bail_id", "in", baux.ids), ("etat", "=", "signe")], order="date"):
            documents.append(("etat-des-lieux", edl, "État des lieux %s" % (
                "d'entrée" if edl.type_edl == "entree" else "de sortie"), edl.date))
        for rev in env["coproerp.locatif.revision"].sudo().search(
                [("bail_id", "in", baux.ids), ("etat", "in", ("programmee", "appliquee"))], order="date_revision"):
            documents.append(("revision", rev, "Révision du loyer au %s" % fmt_date(rev.date_effet or rev.date_revision),
                              rev.date_effet or rev.date_revision))
        for reg in env["coproerp.locatif.regularisation"].sudo().search(
                [("bail_id", "in", baux.ids), ("etat", "=", "validee")], order="date_fin"):
            documents.append(("regularisation", reg, "Régularisation des charges du %s au %s" % (
                fmt_date(reg.date_debut), fmt_date(reg.date_fin)), reg.date_fin))
        for sortie in env["coproerp.locatif.sortie"].sudo().search(
                [("bail_id", "in", baux.ids), ("etat", "in", ("arrete", "restitue"))]):
            documents.append(("sortie", sortie, "Décompte de sortie et dépôt de garantie", sortie.date_remise_cles))
        return sorted(documents, key=lambda d: d[3] or date.min, reverse=True)

    @http.route([RACINE + "/bail"], type="http", auth="user", website=True)
    def location_bail(self, **kw):
        baux = self._loc_baux()
        return self._loc_render("coproerp_extranet_locatif.page_locatif_bail", "loc_bail", besoin="locataire",
                                documents=self._loc_documents(baux))

    DOCUMENTS = {
        "etat-des-lieux": ("coproerp.locatif.etat_lieux", "coproerp_locatif_sortie.report_etat_lieux",
                           [("etat", "=", "signe")]),
        "revision": ("coproerp.locatif.revision", "coproerp_locatif_charges.report_revision",
                     [("etat", "in", ("programmee", "appliquee"))]),
        "regularisation": ("coproerp.locatif.regularisation", "coproerp_locatif_charges.report_regularisation",
                           [("etat", "=", "validee")]),
        "sortie": ("coproerp.locatif.sortie", "coproerp_locatif_sortie.report_sortie",
                   [("etat", "in", ("arrete", "restitue"))]),
    }

    @http.route([RACINE + "/document/<string:type_document>/<int:document_id>"], type="http", auth="user",
                website=True)
    def location_document_pdf(self, type_document, document_id, **kw):
        if type_document not in self.DOCUMENTS:
            raise request.not_found()
        modele, rapport, domaine = self.DOCUMENTS[type_document]
        document = request.env[modele].sudo().search(
            [("id", "=", document_id), ("bail_id", "in", self._loc_baux().ids)] + domaine)
        if not document:
            raise request.not_found()
        return self._loc_pdf(rapport, document, "%s %s" % (type_document, document.name or document.id))
