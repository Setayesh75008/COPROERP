"""Extranet de la gestion locative : accès et cloisonnement.

Lancement (base de TEST uniquement) :
    python odoo-bin -c odoo.conf -d COPROERP-test -i coproerp_extranet_locatif \
        --test-tags /coproerp_extranet_locatif --stop-after-init
"""

from datetime import date

from odoo.exceptions import UserError
from odoo.tests import HttpCase, tagged
from odoo.tests.common import new_test_user


@tagged("post_install", "-at_install", "coproerp_extranet_locatif")
class TestExtranetLocatif(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        env = cls.env
        cls.dossier = env["coproerp.locatif.dossier"].search([], limit=1) or env["coproerp.locatif.dossier"].create({
            "banque_iban": "FR7630001007941234567890185", "banque_titulaire": "Cabinet – compte des mandants"})
        if not cls.dossier.company_id:
            cls.dossier.action_creer_dossier_comptable()
        cls.dossier.banque_iban = "FR7630001007941234567890185"

        def portail(login, nom):
            return new_test_user(env, login=login, groups="base.group_portal", name=nom,
                                 email="%s@example.com" % login, password=login + "-Mdp-2026").partner_id

        cls.helene = portail("helene", "ROUSSEAU Hélène")
        cls.bernard = portail("bernard", "GIRAUD Bernard")
        cls.ines = portail("ines", "MERCIER Inès")
        cls.marc = portail("marc", "LEFEBVRE Marc")

        Mandat = env["coproerp.locatif.mandat"]
        cls.mandat_h = Mandat.create({"proprietaire_id": cls.helene.id, "date_signature": date(2025, 1, 1),
                                      "date_effet": date(2025, 1, 1), "taux_honoraires": 7.0,
                                      "iban_proprietaire": "FR7610278089000002345678901"})
        cls.mandat_b = Mandat.create({"proprietaire_id": cls.bernard.id, "date_signature": date(2025, 1, 1),
                                      "date_effet": date(2025, 1, 1)})
        (cls.mandat_h | cls.mandat_b).action_activer()
        (cls.mandat_h | cls.mandat_b).write({"extranet_actif": True})

        def bail(mandat, locataire, nom):
            bien = env["coproerp.locatif.bien"].create({"name": nom, "mandat_id": mandat.id,
                                                        "street": "27 rue Legendre", "zip": "75017", "city": "Paris"})
            b = env["coproerp.locatif.bail"].create({
                "bien_id": bien.id, "locataire_id": locataire.id, "date_debut": date(2025, 3, 1),
                "loyer_hc": 1000.0, "charges": 100.0, "depot_garantie": 0.0, "indice": "aucun",
                "extranet_accord_date": date(2025, 2, 20)})
            b.action_activer()
            b.extranet_locataire = True
            return b

        cls.bail_ines = bail(cls.mandat_h, cls.ines, "Studio Legendre")
        cls.bail_marc = bail(cls.mandat_b, cls.marc, "T3 Lévis")
        Echeance = env["coproerp.locatif.echeance"]
        cls.mars = Echeance.creer_loyer(cls.bail_ines, date(2025, 3, 1), date(2025, 3, 31), date(2025, 3, 1))
        cls.avril = Echeance.creer_loyer(cls.bail_ines, date(2025, 4, 1), date(2025, 4, 30), date(2025, 4, 1))
        cls.mars_marc = Echeance.creer_loyer(cls.bail_marc, date(2025, 3, 1), date(2025, 3, 31), date(2025, 3, 1))
        env["coproerp.locatif.encaissement"].create({"bail_id": cls.bail_ines.id, "date": date(2025, 3, 5),
                                                     "montant": 1100.0}).action_valider()
        CompteRendu = env["coproerp.locatif.compte_rendu"]
        cls.crg_h = CompteRendu.create({"mandat_id": cls.mandat_h.id, "date_debut": date(2025, 3, 1),
                                        "date_fin": date(2025, 3, 31)})
        cls.crg_b = CompteRendu.create({"mandat_id": cls.mandat_b.id, "date_debut": date(2025, 3, 1),
                                        "date_fin": date(2025, 3, 31)})
        (cls.crg_h | cls.crg_b).action_valider()

    def _connecter(self, partner):
        login = partner.user_ids[:1].login
        self.authenticate(login, login + "-Mdp-2026")

    # ---------------------------------------------------------------
    def test_bailleur_arrive_sur_son_espace(self):
        self._connecter(self.helene)
        reponse = self.url_open("/extranet")
        self.assertTrue(reponse.url.endswith("/extranet/location"))
        self.assertIn("Disponible à vous virer", reponse.text)
        # Les montants s'affichent avec des espaces insécables (1 023,00 €) : on les ramène à des espaces simples
        texte = reponse.text.replace("\u202f", " ").replace("\xa0", " ")
        self.assertIn("1 023,00", texte)  # 1 100 encaissés - 77 d'honoraires
        for url in ("/extranet/location/biens", "/extranet/location/comptes-rendus", "/extranet/location/virements",
                    "/extranet/location/factures", "/extranet/location/revenus-fonciers"):
            reponse = self.url_open(url)
            self.assertEqual(reponse.status_code, 200, url)
        self.assertIn("Studio Legendre", self.url_open("/extranet/location/biens").text)
        self.assertNotIn("T3 Lévis", self.url_open("/extranet/location/biens").text)
        # Les pages du locataire ne lui sont pas ouvertes
        reponse = self.url_open("/extranet/location/loyers")
        self.assertTrue(reponse.url.endswith("/extranet/location"))

    def test_documents_du_bailleur_cloisonnes(self):
        self._connecter(self.helene)
        self.assertEqual(self.url_open("/extranet/location/compte-rendu/%s" % self.crg_h.id).status_code, 200)
        self.assertEqual(self.url_open("/extranet/location/compte-rendu/%s" % self.crg_b.id).status_code, 404)
        self.assertEqual(self.url_open("/extranet/location/revenus-fonciers/2025").status_code, 200)
        self.assertEqual(self.url_open("/extranet/location/revenus-fonciers/1990").status_code, 404)

    def test_locataire_quittances(self):
        self._connecter(self.ines)
        reponse = self.url_open("/extranet/location/loyers")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn(self.mars.name, reponse.text)
        self.assertIn("FR7630001007941234567890185", reponse.text)
        # Mars est payé : quittance ; avril ne l'est pas : avis seulement
        self.assertEqual(self.url_open("/extranet/location/quittance/%s" % self.mars.id).status_code, 200)
        self.assertEqual(self.url_open("/extranet/location/quittance/%s" % self.avril.id).status_code, 404)
        self.assertEqual(self.url_open("/extranet/location/avis/%s" % self.avril.id).status_code, 200)
        # Rien de ce qui concerne un autre locataire ni un propriétaire
        self.assertEqual(self.url_open("/extranet/location/avis/%s" % self.mars_marc.id).status_code, 404)
        self.assertEqual(self.url_open("/extranet/location/compte-rendu/%s" % self.crg_h.id).status_code, 404)
        reponse = self.url_open("/extranet/location/comptes-rendus")
        self.assertTrue(reponse.url.endswith("/extranet/location"))
        self.assertEqual(self.url_open("/extranet/location/bail").status_code, 200)

    def test_acces_retire(self):
        self.bail_ines.action_retirer_acces_extranet()
        self._connecter(self.ines)
        reponse = self.url_open("/extranet/location")
        self.assertIn("Aucun mandat de gestion ni aucun bail", reponse.text)
        self.assertEqual(self.url_open("/extranet/location/quittance/%s" % self.mars.id).status_code, 404)

    def test_boutons_donner_acces(self):
        bail = self.bail_ines
        bail.write({"extranet_locataire": False, "extranet_accord_date": False})
        with self.assertRaises(UserError):
            bail.action_donner_acces_extranet()  # pas d'accord du locataire
        bail.extranet_accord_date = date(2025, 2, 20)
        action = bail.action_donner_acces_extranet()
        self.assertEqual(action["res_model"], "portal.wizard")
        self.assertIn(self.ines.id, action["context"]["active_ids"])
        self.assertTrue(bail.extranet_locataire)
        self.mandat_h.extranet_actif = False
        action = self.mandat_h.action_donner_acces_extranet()
        self.assertEqual(action["context"]["active_ids"], [self.helene.id])
        self.assertTrue(self.mandat_h.extranet_actif)
