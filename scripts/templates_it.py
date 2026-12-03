"""Réduit - traduzione italiana delle email del server Vaultwarden.
Applicata da vps-templates.sh PRIMA della sostituzione Vaultwarden -> Réduit.
Ogni voce: (regex, sostituzione). Le frasi non trovate restano in inglese (avviso, non errore).
"""
import re


def V(name, triple=False):
    """variabile Handlebars in qualsiasi markup: {{x}}, {{{x}}}, *{{x}}*, <b>{{x}}</b>"""
    n = re.escape(name)
    return rf'(\*\{{\{{{n}\}}\}}\*|<b[^>]*>\{{\{{{n}\}}\}}</b>|\{{\{{\{{{n}\}}\}}\}}|\{{\{{{n}\}}\}})'


WV = r'<a href="\{\{url\}\}/">web vault</a>'
URLP = r'\(\s?\{\{url\}\}\s?\)'

T = [
    # --- oggetti (prima riga dei modelli) ---
    (rf'^Join {V("org_name")}$', r'Invito a entrare in \1'),
    (rf'^Invitation to {V("org_name")} accepted$', r'Invito a \1 accettato'),
    (rf'^Invitation to {V("org_name")} confirmed$', r'Accesso a \1 confermato'),
    (rf'^Your access to {V("org_name")} has been revoked\.?$', r'Il tuo accesso a \1 è stato revocato'),
    (rf'^Admin account recovery from {V("org_name")} organization$', r'Recupero account da parte dell\'amministratore di \1'),
    (rf'^New Device Logged In From {V("device_name")}$', r'Nuovo accesso da \1'),
    (rf'^Incomplete Two-Step Login From {V("device_name")}$', r'Accesso in due passaggi non completato da \1'),
    (rf'^Two-Step Login Recovered From {V("ip")}$', r'Accesso in due passaggi disattivato con il codice di recupero da \1'),
    (rf'^Emergency access contact {V("grantee_email")} accepted$', r'Contatto di emergenza \1: invito accettato'),
    (rf'^Emergency access contact for {V("grantor_name")} confirmed$', r'Sei contatto di emergenza di \1'),
    (rf'^Emergency access request for {V("grantor_name")} approved$', r'Accesso di emergenza a \1 approvato'),
    (rf'^Emergency access request by {V("grantee_name")} initiated$', r'Richiesta di accesso di emergenza da \1'),
    (rf'^Emergency access request to {V("grantor_name")} rejected$', r'Accesso di emergenza a \1 rifiutato'),
    (rf'^Emergency access request by {V("grantee_name")} is pending$', r'Richiesta di accesso di emergenza da \1 in attesa'),
    (rf'^Emergency access request by {V("grantee_name")} granted$', r'Accesso di emergenza concesso a \1'),
    (rf'^Emergency access for {V("grantor_name")}$', r'Contatto di emergenza per \1'),
    (r'^Vaultwarden SMTP Test$', 'Réduit - email di prova'),
    (r'^Vaultwarden Login Verification Code$', 'Réduit - codice di accesso'),
    (r'^Your Vaultwarden Verification Code$', 'Réduit - codice di verifica'),
    (r'^Your master password hint$', 'Suggerimento della master password'),
    (r'^Sorry, you have no password hint\.\.\.$', 'Nessun suggerimento per la master password'),
    (r'^Verify Your Email$', 'Verifica il tuo indirizzo email'),
    (r'^Your Email Change$', 'Modifica del tuo indirizzo email'),
    (r'^Your Email Changed$', 'Il tuo indirizzo email è cambiato'),
    (r'^Delete Your Account$', 'Eliminazione del tuo account'),
    (r'^Welcome$', 'Benvenuto in Réduit'),

    # --- invito organizzazione ---
    (rf'You have been invited to join the {V("org_name")} organization\.', r'Sei stato invitato a entrare nell\'organizzazione \1 su Réduit, il gestore di password di Infoservice.'),
    (r'Click here to join:', 'Clicca qui per entrare:'),
    (r'Join Organization Now', 'Entra nell\'organizzazione'),
    (r'If you do not wish to join this organization, you can safely ignore this email\.', 'Se non desideri entrare in questa organizzazione, puoi ignorare questa email.'),
    (rf'This email is to notify you that {V("email")} has accepted your invitation to join {V("org_name")}\.',
     r'Ti informiamo che \1 ha accettato l\'invito a entrare in \2.'),
    (r'Please log in via \{\{url\}\} to the vaultwarden server and confirm them from the organization management page\.',
     'Accedi a {{url}} e conferma l\'utente dalla pagina di gestione dell\'organizzazione.'),
    (r'Please <a href="\{\{url\}\}/">log in</a> to the vaultwarden server and confirm them from the organization management page\.',
     '<a href="{{url}}/">Accedi</a> e conferma l\'utente dalla pagina di gestione dell\'organizzazione.'),
    (r'If you do not wish to confirm this user, you can also remove them from the organization on the same page\.',
     'Se non vuoi confermarlo, dalla stessa pagina puoi anche rimuoverlo dall\'organizzazione.'),
    (rf'This email is to notify you that you have been confirmed as a user of {V("org_name")}\.',
     r'Ti informiamo che il tuo accesso all\'organizzazione \1 è stato confermato.'),
    (r'Any collections and logins being shared with you by this organization will now appear in your Vaultwarden vault at \{\{url\}\}\.',
     'Le raccolte e le password che l\'organizzazione condivide con te ora compaiono nella tua cassaforte Réduit su {{url}}.'),
    (r'Any collections and logins being shared with you by this organization will now appear in your Vaultwarden vault\.',
     'Le raccolte e le password che l\'organizzazione condivide con te ora compaiono nella tua cassaforte Réduit.'),
    (r'<a href="\{\{url\}\}/">Log in</a>', '<a href="{{url}}/">Accedi</a>'),
    (rf'Your user account has been removed from the {V("org_name")} organization because you do not have two-step login configured\.',
     r'Il tuo account è stato rimosso dall\'organizzazione \1 perché non hai attivato la verifica in due passaggi.'),
    (r'Before you can re-join this organization you need to set up two-step login on your user account\.',
     'Per rientrare nell\'organizzazione devi prima attivare la verifica in due passaggi sul tuo account.'),
    (r'You can enable two-step login in your account settings\.', 'Puoi attivarla dalle impostazioni del tuo account.'),
    (rf'Your access to the {V("org_name")} organization has been revoked because you are a part of another organization\. The {V("org_name")} organization has enabled a policy that prevents users from being a part of multiple organizations\. Before your access can be restored you need to leave all other organizations or join with a different account\.',
     r'Il tuo accesso all\'organizzazione \1 è stato revocato perché fai parte di un\'altra organizzazione. \2 prevede che i suoi utenti appartengano a una sola organizzazione: per ripristinare l\'accesso devi uscire dalle altre organizzazioni oppure entrare con un account diverso.'),

    # --- recupero account / 2FA / codici ---
    (rf'The master password for {V("user_name")} has been changed\.', r'La master password di \1 è stata cambiata.'),
    (r'Your two-step verification providers have been reset\.', 'I metodi di verifica in due passaggi del tuo account sono stati azzerati.'),
    (r' Email two factor has been activated as a fallback\.', ' Come alternativa è stata attivata la verifica tramite email.'),
    (r'If you did not initiate this request, please reach out to your administrator immediately\.', 'Se non hai richiesto tu questa operazione, contatta subito il tuo amministratore.'),
    (r'Your two-step verification code is:', 'Il tuo codice di verifica in due passaggi è:'),
    (r'Use this code to complete logging in with Vaultwarden\.', 'Usa questo codice per completare l\'accesso a Réduit.'),
    (r'Your email verification code is:', 'Il tuo codice di verifica è:'),
    (r'Use this code to complete the protected action in Vaultwarden\.', 'Usa questo codice per completare l\'operazione protetta in Réduit.'),
    (r'Two-step login on your account has been disabled by using the account\'s recovery code\.',
     'La verifica in due passaggi del tuo account è stata disattivata usando il codice di recupero.'),
    (r'If you did not perform this action, you should immediately take steps to secure your account\.',
     'Se non sei stato tu, metti subito in sicurezza il tuo account.'),
    (r'Someone attempted to log into your account with the correct master password, but did not provide the correct token or action required to complete the two-step login process within \{\{time_limit\}\} minutes of the initial login attempt\.',
     'Qualcuno ha provato ad accedere al tuo account con la master password corretta, ma non ha completato la verifica in due passaggi entro {{time_limit}} minuti.'),
    (r'If this was not you or someone you authorized, then you should change your master password as soon as possible, as it is likely to be compromised\.',
     'Se non eri tu o una persona autorizzata, cambia al più presto la master password: probabilmente è stata compromessa.'),

    # --- nuovo dispositivo ---
    (r'Your account was just logged into from a new device\.', 'È stato appena effettuato un accesso al tuo account da un nuovo dispositivo.'),
    (rf'You can deauthorize all devices that have access to your account from the web vault {URLP} under Settings > My Account > Deauthorize Sessions\.',
     'Puoi disconnettere tutti i dispositivi dal tuo account dalla cassaforte web ({{url}}) in Impostazioni > Il mio account > Annulla autorizzazione sessioni.'),
    (rf'You can deauthorize all devices that have access to your account from the {WV} under Settings > My Account > Deauthorize Sessions\.',
     'Puoi disconnettere tutti i dispositivi dal tuo account dalla <a href="{{url}}/">cassaforte web</a> in Impostazioni > Il mio account > Annulla autorizzazione sessioni.'),
    (r'<b>Date:?</b>:? ', '<b>Data:</b> '), (r'\* Date:', '* Data:'),
    (r'<b>IP Address:</b>', '<b>Indirizzo IP:</b>'), (r'\* IP Address:', '* Indirizzo IP:'),
    (r'<b>Device Name:</b>', '<b>Dispositivo:</b>'), (r'\* Device Name:', '* Dispositivo:'),
    (r'<b>Device Type:</b>', '<b>Tipo di dispositivo:</b>'), (r'\* Device Type:', '* Tipo di dispositivo:'),

    # --- suggerimento password / eliminazione account ---
    (r'You \(or someone\) recently requested your master password hint\. Unfortunately, your account does not have a master password hint\.',
     'Tu (o qualcun altro) hai richiesto il suggerimento della master password, ma per il tuo account non è stato impostato nessun suggerimento.'),
    (r'You \(or someone\) recently requested your master password hint\.', 'Tu (o qualcun altro) hai richiesto il suggerimento della master password.'),
    (r'Your hint is:', 'Il tuo suggerimento è:'),
    (r'Log in to the web vault:', 'Accedi alla cassaforte web:'), (r'Log in: <a href="\{\{url\}\}/">Web Vault</a>', 'Accedi: <a href="{{url}}/">cassaforte web</a>'),
    (r'If you cannot remember your master password, there is no way to recover your data\. The only option to gain access to your account again is to delete the account \(\s?\{\{url\}\}/#/recover-delete\s?\) so that you can register again and start over\. All data associated with your account will be deleted\.',
     "Se non ricordi la master password non c'è modo di recuperare i dati. Contatta Infoservice: se il tuo account fa parte di un'organizzazione con recupero account attivo, l'amministratore può reimpostarla. In alternativa puoi eliminare l'account ( {{url}}/#/recover-delete ) e registrarti di nuovo: tutti i dati verranno cancellati."),
    (r'If you cannot remember your master password, there is no way to recover your data\. The only option to gain access to your account again is to <a href="\{\{url\}\}/#/recover-delete">delete the account</a> so that you can register again and start over\. All data associated with your account will be deleted\.',
     "Se non ricordi la master password non c'è modo di recuperare i dati. Contatta Infoservice: se il tuo account fa parte di un'organizzazione con recupero account attivo, l'amministratore può reimpostarla. In alternativa puoi <a href=\"{{url}}/#/recover-delete\">eliminare l'account</a> e registrarti di nuovo: tutti i dati verranno cancellati."),
    (r'If you did not request your master password hint you can safely ignore this email\.', 'Se non hai richiesto tu il suggerimento, puoi ignorare questa email.'),
    (r'Click the link below to delete your account\.', 'Clicca sul link qui sotto per eliminare il tuo account.'),
    (r'Delete Your Account:', 'Elimina il tuo account:'),
    (r'(?<=>\n)(\s*)Delete Your Account(?=\n)', r'\1Elimina il tuo account'),
    (r'If you did not request this email to delete your account, you can safely ignore this email\.', 'Se non hai richiesto tu l\'eliminazione dell\'account, puoi ignorare questa email.'),

    # --- verifica email / benvenuto / cambio email ---
    (r'Verify this email address to finish creating your account by clicking the link below\.', 'Clicca sul link qui sotto per verificare il tuo indirizzo email e completare la creazione dell\'account.'),
    (r'Verify this email address for your account by clicking the link below\.', 'Clicca sul link qui sotto per verificare l\'indirizzo email del tuo account.'),
    (r'Verify Email Address Now:', 'Verifica l\'indirizzo email:'),
    (r'(?<=>\n)(\s*)Verify Email Address Now(?=\n)', r'\1Verifica l\'indirizzo email'),
    (r'If you did not request to verify your account, you can safely ignore this email\.', 'Se non hai richiesto tu la verifica, puoi ignorare questa email.'),
    (r'Thank you for creating an account at (\{\{url\}\}|<a href="\{\{url\}\}/">\{\{url\}\}</a>)\. You may now log in with your new account\.', r'Grazie per aver creato un account su \1. Ora puoi accedere con il tuo nuovo account.'),
    (r'Thank you for creating an account at (\{\{url\}\}|<a href="\{\{url\}\}/">\{\{url\}\}</a>)\. Before you can login with your new account, you must verify this email address by clicking the link below\.',
     r'Grazie per aver creato un account su \1. Prima di accedere devi verificare questo indirizzo email cliccando sul link qui sotto.'),
    (r'If you did not request to create an account, you can safely ignore this email\.', 'Se non hai richiesto tu la creazione dell\'account, puoi ignorare questa email.'),
    (r'To finalize changing your email address enter the following code in web vault:', 'Per completare il cambio di indirizzo email inserisci questo codice nella cassaforte web:'),
    (r'If you did not try to change (your|an) email address, contact your administrator\.', 'Se non hai provato tu a cambiare indirizzo email, contatta il tuo amministratore.'),
    (r'Your email was changed in your SSO Provider\. Please update your email in Account Settings \(\{\{url\}\}\)\.', 'Il tuo indirizzo email è cambiato nel sistema di accesso Infoservice. Aggiornalo nelle impostazioni dell\'account ({{url}}).'),
    (r'Your email was changed in your SSO Provider\. Please update your email in <a href="\{\{url\}\}/">Account Settings</a>\.', 'Il tuo indirizzo email è cambiato nel sistema di accesso Infoservice. Aggiornalo nelle <a href="{{url}}/">impostazioni dell\'account</a>.'),

    # --- prova SMTP ---
    (r'This is a test email to verify the SMTP configuration for', 'Questa è un\'email di prova per verificare la configurazione di invio di'),
    (r'When you can read this email it is probably configured correctly\.', 'Se riesci a leggerla, la configurazione funziona correttamente.'),

    # --- accesso di emergenza (frasi principali) ---
    (rf'You have been invited to become an emergency contact for {V("grantor_name")}\.', r'Sei stato invitato a diventare contatto di emergenza di \1.'),
    (r'Become emergency contact', 'Diventa contatto di emergenza'),
    (rf'If you do not wish to become an emergency contact for {V("grantor_name")}, you can safely ignore this email\.', r'Se non desideri diventare contatto di emergenza di \1, puoi ignorare questa email.'),
    (rf'{V("grantor_name")} has rejected your emergency access request\.', r'\1 ha rifiutato la tua richiesta di accesso di emergenza.'),
    (r'If you do nothing, the request will automatically be approved after (\{\{\w+\}\}|<b[^>]*>\{\{\w+\}\}</b>) day\(s\)\.', r'Se non fai nulla, la richiesta sarà approvata automaticamente dopo \1 giorni.'),
    # --- accesso di emergenza (altre frasi) ---
    (r'To accept this invite, click the following link:', 'Per accettare l\'invito clicca sul link seguente:'),
    (rf'This email is to notify you that {V("grantee_email")} has accepted your invitation to become an emergency access contact\.',
     r'Ti informiamo che \1 ha accettato l\'invito a diventare tuo contatto di emergenza.'),
    (rf'To confirm this user, log into the (web vault {URLP}|{WV}), go to settings and confirm the user\.',
     'Per confermarlo accedi alla cassaforte web ({{url}}), vai nelle impostazioni e conferma l\'utente.'),
    (r'If you do not wish to confirm this user, you can also remove them on the same page\.', 'Se non vuoi confermarlo, dalla stessa pagina puoi anche rimuoverlo.'),
    (rf'This email is to notify you that you have been confirmed as an emergency access contact for {V("grantor_name")}\.',
     r'Ti informiamo che sei stato confermato come contatto di emergenza di \1.'),
    (rf'You can now initiate emergency access requests from the (web vault {URLP}|{WV})\.', 'Ora puoi avviare richieste di accesso di emergenza dalla cassaforte web ({{url}}).'),
    (rf'{V("grantor_name")} has approved your emergency access request\. You may now login on the (web vault {URLP}|{WV}) and access their account\.',
     r'\1 ha approvato la tua richiesta di accesso di emergenza. Ora puoi accedere al suo account dalla cassaforte web ({{url}}).'),
    (rf'{V("grantee_name")} has initiated an emergency access request to {V("atype")} your account\. You may login on the (web vault {URLP}|{WV}) and manually approve or reject this request\.',
     r'\1 ha avviato una richiesta di accesso di emergenza al tuo account (tipo: \2). Puoi approvarla o rifiutarla dalla cassaforte web ({{url}}).'),
    (rf'{V("grantee_name")} has a pending emergency access request to {V("atype")} your account\. You may login on the (web vault {URLP}|{WV}) and manually approve or reject this request\.',
     r'\1 ha una richiesta di accesso di emergenza in attesa per il tuo account (tipo: \2). Puoi approvarla o rifiutarla dalla cassaforte web ({{url}}).'),
    (rf'{V("grantee_name")} has been granted emergency access to {V("atype")} your account\. You may login on the (web vault {URLP}|{WV}) and manually revoke this request\.',
     r'A \1 è stato concesso l\'accesso di emergenza al tuo account (tipo: \2). Puoi revocarlo dalla cassaforte web ({{url}}).'),

    # --- cambio email verso indirizzo già usato ---
    (r'A user \(\{\{ acting_address \}\}\) recently tried to change their account to use this email address \(\{\{ existing_address \}\}\)\. An account already exists with this email \(\{\{ existing_address \}\}\)\.',
     'Un utente ({{ acting_address }}) ha provato a spostare il suo account su questo indirizzo email ({{ existing_address }}), ma esiste già un account con questo indirizzo.'),
    (r'A user \(\{\{ acting_address \}\}\) recently tried to change their account to use this email address \(\{\{ existing_address \}\}\)\. You already have been invited to join Vaultwarden using this address\.',
     'Un utente ({{ acting_address }}) ha provato a spostare il suo account su questo indirizzo email ({{ existing_address }}), ma hai già ricevuto un invito a Réduit con questo indirizzo.'),
    (r'To change your email address you first would have to delete the account associated with this email address \(\{\{ existing_address \}\}\):',
     'Per usare questo indirizzo devi prima eliminare l\'account a cui è associato ({{ existing_address }}):'),
    (r'Request account deletion', 'Richiedi l\'eliminazione dell\'account'),
    (r'Once that is done you can change the email address of your existing account to this address\. Any invitation would have to be redone\.',
     'Fatto questo potrai spostare il tuo account su questo indirizzo. Gli eventuali inviti andranno ripetuti.'),

]


def translate(text):
    """restituisce (testo_tradotto, numero_sostituzioni)"""
    n = 0
    for pat, rep in T:
        rep = rep.replace("\\'", "'")   # apostrofi scritti come \' nelle stringhe raw
        text, k = re.subn(pat, rep, text, flags=re.M)
        n += k
    return text, n
