<!--#include file="includes/inc-common.asp"-->
<%
'--------------------------------------------------------------------------
' cont_Area riservata_Reduit.asp (04/12/2026) - password manager Reduit
'
' Indirizzo: Default.asp?np=Area riservata&nsp=Reduit
'
' Clienti: stato del servizio per la propria azienda, pulsante per aprire la
'   cassaforte web, programmi da scaricare, istruzioni per app e browser.
' Amministratori: attivazione per azienda (scelta del referente che riceve
'   l'invito). L'organizzazione viene creata dalla VPS (reduit-cliente
'   sincronizza, ogni 15 minuti) che legge le richieste da reduit-ponte.asp e
'   copia gli accessi del portale nella raccolta "Servizio Infoservice".
'   Nessuna email parte finche' un amministratore non preme "Attiva".
'--------------------------------------------------------------------------

Const RDP_URL = "https://reduit.infoservicelab.it"

Call Rdp_Pagina()

Function Rdp_H( s )
	Rdp_H = Server.HTMLEncode( "" & s )
End Function

Function Rdp_Long( v )
	Rdp_Long = 0
	If IsNumeric( "" & v ) And "" & v <> "" Then Rdp_Long = CLng( v )
End Function

Function Rdp_N( s, maxlen )
	Dim t
	t = Left( Trim( "" & s ), maxlen )
	If t = "" Then Rdp_N = "NULL" Else Rdp_N = "N'" & Replace( t, "'", "''" ) & "'"
End Function

Function Rdp_Esegui( sql )
	Rdp_Esegui = ""
	On Error Resume Next
	Ismdb_Execute( sql )
	If Err.Number <> 0 Then Rdp_Esegui = Err.Description & " (" & Err.Number & ")"
	Err.Clear
	On Error Goto 0
End Function

Sub Rdp_Prepara()
	If Application( "rdp_prepara_ok" ) = "2" Then Exit Sub
	If Rdp_Esegui( "IF OBJECT_ID('reduit_clienti', 'U') IS NULL CREATE TABLE reduit_clienti (" & _
		"azienda_id int NOT NULL PRIMARY KEY, stato nvarchar(20) NOT NULL, admin_user_id int NULL, org_id nvarchar(40) NULL, " & _
		"messaggio nvarchar(400) NULL, richiesto datetime NULL, richiesto_da int NULL, aggiornato datetime NULL, " & _
		"sincronizzato datetime NULL, voci int NULL)" ) = "" And _
	   Rdp_Esegui( "IF COL_LENGTH('reduit_clienti', 'ref_prec_email') IS NULL ALTER TABLE reduit_clienti ADD ref_prec_email nvarchar(200) NULL, ref_da_cambiare bit NULL" ) = "" Then
		Application.Lock
		Application( "rdp_prepara_ok" ) = "2"
		Application.Unlock
	End If
End Sub

' (05/12/2026) pagina di accesso di Reduit con l'email dell'utente del portale gia' scritta
Function Rdp_UrlAccesso()
	Dim em
	em = ""
	On Error Resume Next
	em = Trim( "" & Ismdb_Drecset( "SELECT email FROM users WHERE ID = " & Rdp_Long( Session( "Is_login_user_id" ) ) )( 0 ) )
	Err.Clear
	On Error Goto 0
	If InStr( em, "@" ) > 1 Then
		Rdp_UrlAccesso = RDP_URL & "/#/login?email=" & Server.URLEncode( em )
	Else
		Rdp_UrlAccesso = RDP_URL
	End If
End Function

Function Rdp_Link( extra )
	Rdp_Link = "Default.asp?np=Area%20riservata&nsp=Reduit" & extra
End Function

Function Rdp_Data( v )
	If IsNull( v ) Or IsEmpty( v ) Then Rdp_Data = "-" Else Rdp_Data = FormatDateTime( v, 2 ) & " " & Left( FormatDateTime( v, 4 ), 5 )
End Function

Function Rdp_Stato( s )
	Select Case "" & s
		Case "attivo" : Rdp_Stato = "<span class=""st ok"">attivo</span>"
		Case "richiesto" : Rdp_Stato = "<span class=""st att"">in attivazione</span>"
		Case "errore" : Rdp_Stato = "<span class=""st ko"">errore</span>"
		Case Else : Rdp_Stato = "<span class=""st"">non attivo</span>"
	End Select
End Function

' utenti attivi con email di un'azienda (diretti o tramite la sede); senza ORDER BY
' perche' serve anche come sottoquery (SQL Server non lo accetta li')
Function Rdp_UtentiSql( az )
	Rdp_UtentiSql = "SELECT U.ID, U.nome, U.cognome, U.email FROM users U LEFT JOIN sedi S ON S.ID = U.sede_id " & _
		"WHERE (U.azienda_id = " & Rdp_Long( az ) & " OR S.azienda_id = " & Rdp_Long( az ) & ") AND U.attivo <> 0 " & _
		"AND U.email LIKE '%_@_%._%'"
End Function

' nome breve dell'azienda (quello di rapportini e fatture): espressione SQL sulla
' tabella con alias "az". La colonna si cerca una volta sola fra quelle di aziende.
Function Rdp_NomeSql()
	Dim c, rs
	' (05/12/2026) nome breve di rapportini e fatture: aziende.ragsocB
	Rdp_NomeSql = "COALESCE(NULLIF(LTRIM(RTRIM(az.ragsocB)), ''), az.ragsoc)"
	Exit Function
	c = "" & Application( "rdp_col_breve" )
	If c = "" Then
		c = "-"
		On Error Resume Next
		Set rs = Ismdb_Drecset( "SELECT TOP 1 name FROM sys.columns WHERE object_id = OBJECT_ID('aziende') AND " & _
			"(name LIKE '%brev%' OR name LIKE '%sigla%' OR name LIKE '%cort%' OR name = 'nome') ORDER BY CASE WHEN name LIKE '%brev%' THEN 0 ELSE 1 END" )
		If Err.Number = 0 Then
			If Not rs.EOF Then c = "" & rs( "name" )
			rs.Close
		End If
		Err.Clear
		On Error Goto 0
		Application.Lock
		Application( "rdp_col_breve" ) = c
		Application.Unlock
	End If
	If c = "-" Then
		Rdp_NomeSql = "az.ragsoc"
	Else
		Rdp_NomeSql = "COALESCE(NULLIF(LTRIM(RTRIM(az.[" & c & "])), ''), az.ragsoc)"
	End If
End Function

'--------------------------------------------------------------------------
Sub Rdp_Stile()
	%>
	<style type="text/css">
		.rd { font-family:Arial, Helvetica, sans-serif; font-size:13px; color:#111C2B; }
		.rd .box { background:#fff; border:1px solid #d9dee5; border-radius:8px; padding:14px 18px; margin:10px 0; }
		.rd h3 { margin:0 0 8px; color:#1A3564; font-size:15px; }
		.rd .g { color:#566275; }
		.rd .grande { display:inline-block; background:#1D386C; color:#fff !important; text-decoration:none; padding:10px 20px; border-radius:6px; font-weight:bold; font-size:14px; }
		.rd .grande:hover { background:#2D4F8F; }
		.rd table.t { border-collapse:collapse; width:100%; }
		.rd table.t th { background:#1A3564; color:#fff; text-align:left; padding:5px 6px; font-size:11px; font-weight:normal; }
		.rd table.t td { border-bottom:1px solid #D5DCE6; padding:5px 6px; vertical-align:middle; }
		.rd .st { display:inline-block; padding:1px 8px; border-radius:10px; background:#EEF1F5; color:#566275; font-size:11px; }
		.rd .st.ok { background:#eaf6ea; color:#2E7D32; } .rd .st.att { background:#FFF4E5; color:#8A4B00; } .rd .st.ko { background:#fdecea; color:#B42318; }
		.rd .msg-ok { padding:8px 12px; border-radius:6px; background:#eaf6ea; color:#2E7D32; font-weight:bold; margin:8px 0; }
		.rd .msg-ko { padding:8px 12px; border-radius:6px; background:#fdecea; color:#B42318; font-weight:bold; margin:8px 0; }
		.rd ul { margin:6px 0 0 18px; padding:0; } .rd li { margin:3px 0; }
		.rd code { background:#F3F5F8; padding:1px 5px; border-radius:3px; }
	</style>
	<%
End Sub

'--------------------------------------------------------------------------
' PARTE PER TUTTI: come si usa
'--------------------------------------------------------------------------
Sub Rdp_Istruzioni()
	Dim dl
	dl = Trim( Segreto( "REDUIT_DOWNLOAD" ) )
	If dl = "" Then dl = "https://github.com/infoserviceIT/reduit/releases/tag/desktop-latest"
	%>
	<div class="box">
		<h3>Come si usa</h3>
		<ul>
			<li><b>Dal browser:</b> <a href="<%= Rdp_H( Rdp_UrlAccesso() ) %>" target="_blank" rel="noopener"><%= RDP_URL %></a>, con la tua email e la tua password principale di R&eacute;duit (non &egrave; quella del portale).</li>
			<li><b>Programma per Windows e Mac:</b> <a href="<%= Rdp_H( dl ) %>" target="_blank" rel="noopener">scarica R&eacute;duit</a> (gi&agrave; collegato al server di Infoservice).</li>
			<li><b>Estensione del browser</b> (compila le password nei siti): installa l'estensione ufficiale <i>Bitwarden</i> per
				<a href="https://chromewebstore.google.com/detail/nngceckbapebfimnlniiiahkandclblb" target="_blank" rel="noopener">Chrome</a>,
				<a href="https://microsoftedge.microsoft.com/addons/detail/jbkfoedolllekgbhcbcoahefnbanhhlh" target="_blank" rel="noopener">Edge</a>,
				<a href="https://addons.mozilla.org/firefox/addon/bitwarden-password-manager/" target="_blank" rel="noopener">Firefox</a> o
				<a href="https://apps.apple.com/app/bitwarden/id1352778147" target="_blank" rel="noopener">Safari</a>.
				Prima di entrare scegli <i>Accesso a: self-hosted</i> e scrivi <code><%= RDP_URL %></code>.</li>
			<li><b>Telefono:</b> app <i>Bitwarden</i> per <a href="https://apps.apple.com/app/bitwarden-password-manager/id1137397744" target="_blank" rel="noopener">iPhone</a> o
				<a href="https://play.google.com/store/apps/details?id=com.x8bit.bitwarden" target="_blank" rel="noopener">Android</a>, con lo stesso indirizzo self-hosted.</li>
		</ul>
		<p class="g" style="margin:10px 0 0;">La password principale la conosci solo tu: Infoservice non la vede e non la salva.
		Se la dimentichi, Infoservice pu&ograve; reimpostarla per te (recupero dell'account dell'organizzazione).</p>
	</div>
	<%
End Sub

'--------------------------------------------------------------------------
' PARTE DEL CLIENTE
'--------------------------------------------------------------------------
Sub Rdp_Cliente()
	Dim az, rs, stato, ref
	az = Rdp_Long( Session( "Is_login_azienda_id" ) )
	stato = "" : ref = ""
	Set rs = Ismdb_Drecset( "SELECT r.stato, u.nome, u.cognome, u.email FROM reduit_clienti r LEFT JOIN users u ON u.ID = r.admin_user_id WHERE r.azienda_id = " & az )
	If Not rs.EOF Then
		stato = "" & rs( "stato" )
		ref = Trim( rs( "nome" ) & " " & rs( "cognome" ) )
	End If
	rs.Close
	Set rs = Nothing
	%>
	<div class="box">
		<h3>R&eacute;duit &middot; <%= Rdp_H( Session( "Is_login_azienda_ragsoc" ) ) %> <%= Rdp_Stato( stato ) %></h3>
		<% If stato = "attivo" Then %>
			<p>La cassaforte delle password della tua azienda &egrave; attiva. Nella raccolta <b>Servizio Infoservice</b> trovi, in sola lettura,
			gli accessi che Infoservice usa per l'assistenza (server, AnyDesk, FortLink...): sono aggiornati in automatico.
			Nella raccolta <b>Azienda</b> potete salvare le vostre password.</p>
			<% If ref <> "" Then %><p class="g">Referente per l'azienda: <%= Rdp_H( ref ) %>. Per aggiungere colleghi chiedi a lui o a Infoservice.</p><% End If %>
			<p style="margin:14px 0 4px;"><a class="grande" href="<%= Rdp_H( Rdp_UrlAccesso() ) %>" target="_blank" rel="noopener">&#128274; Apri la cassaforte</a></p>
		<% ElseIf stato = "richiesto" Then %>
			<p>Stiamo preparando la cassaforte della tua azienda: entro pochi minuti il referente riceve un'email di invito da R&eacute;duit.</p>
		<% Else %>
			<p>R&eacute;duit &egrave; il gestore di password di Infoservice: le password della tua azienda cifrate su un server in Europa,
			condivise in sicurezza con i colleghi e con i tecnici di Infoservice.</p>
			<p>Il servizio non &egrave; ancora attivo per la tua azienda: <b>chiedilo a Infoservice</b>.</p>
		<% End If %>
	</div>
	<%
	If stato = "attivo" Then Call Rdp_Istruzioni()
End Sub

'--------------------------------------------------------------------------
' PARTE DEGLI AMMINISTRATORI
'--------------------------------------------------------------------------
Function Rdp_Token()
	If Len( "" & Session( "Rdp_tok" ) ) <> 32 Then Session( "Rdp_tok" ) = LCase( Pw_Sale() & Pw_Sale() )
	Rdp_Token = Session( "Rdp_tok" )
End Function

Sub Rdp_GestisciPost( ByRef msgOk, ByRef msgErr )
	Dim azione, az, uid, n, e, stato
	msgOk = "" : msgErr = ""
	If Request.Form( "rd_azione" ).Count = 0 Then Exit Sub
	If Len( "" & Session( "Rdp_tok" ) ) <> 32 Or "" & Request.Form( "tok" ) <> "" & Session( "Rdp_tok" ) Then
		msgErr = "Richiesta non valida: ricarica la pagina e riprova." : Exit Sub
	End If
	azione = "" & Request.Form( "rd_azione" )
	az = Rdp_Long( Request.Form( "az" ) )
	If az <= 1 Then msgErr = "Azienda non valida." : Exit Sub
	stato = ""
	On Error Resume Next
	stato = "" & Ismdb_Drecset( "SELECT stato FROM reduit_clienti WHERE azienda_id = " & az )( 0 )
	Err.Clear
	On Error Goto 0

	Select Case azione
		Case "attiva"
			uid = Rdp_Long( Request.Form( "uid" ) )
			n = 0
			On Error Resume Next
			n = Rdp_Long( Ismdb_Drecset( "SELECT COUNT(*) FROM (" & Rdp_UtentiSql( az ) & ") X WHERE X.ID = " & uid )( 0 ) )
			Err.Clear
			On Error Goto 0
			If n = 0 Then msgErr = "Scegli il referente fra gli utenti dell'azienda con un'email." : Exit Sub
			If stato = "attivo" Then msgErr = "R&eacute;duit &egrave; gi&agrave; attivo per questa azienda." : Exit Sub
			If stato = "" Then
				e = Rdp_Esegui( "INSERT INTO reduit_clienti (azienda_id, stato, admin_user_id, richiesto, richiesto_da, aggiornato) VALUES (" & _
					az & ", N'richiesto', " & uid & ", GETDATE(), " & Rdp_Long( Session( "Is_login_user_id" ) ) & ", GETDATE())" )
			Else
				e = Rdp_Esegui( "UPDATE reduit_clienti SET stato = N'richiesto', admin_user_id = " & uid & ", messaggio = NULL, richiesto = GETDATE(), " & _
					"richiesto_da = " & Rdp_Long( Session( "Is_login_user_id" ) ) & ", aggiornato = GETDATE() WHERE azienda_id = " & az )
			End If
			If e = "" Then
				msgOk = "Richiesta registrata: entro 15 minuti la VPS crea l'organizzazione e manda l'invito al referente."
				Call IsLogDb2( LOG_MODIFICATO, "reduit", az, "attivazione richiesta, referente " & uid )
			Else
				msgErr = e
			End If
		Case "referente"
			' (05/12/2026) nuovo referente: la VPS invita il nuovo e toglie il vecchio alla prossima passata
			uid = Rdp_Long( Request.Form( "uid" ) )
			If stato <> "attivo" Then msgErr = "Il referente si cambia solo per un'azienda con R&eacute;duit attivo." : Exit Sub
			n = 0
			On Error Resume Next
			n = Rdp_Long( Ismdb_Drecset( "SELECT COUNT(*) FROM (" & Rdp_UtentiSql( az ) & ") X WHERE X.ID = " & uid )( 0 ) )
			Err.Clear
			On Error Goto 0
			If n = 0 Then msgErr = "Scegli il nuovo referente fra gli utenti dell'azienda con un'email." : Exit Sub
			' email del referente di adesso (se c'era gia' un cambio in corso resta quella di partenza)
			e = Rdp_Esegui( "UPDATE r SET ref_prec_email = CASE WHEN r.ref_da_cambiare = 1 THEN r.ref_prec_email ELSE u.email END, " & _
				"admin_user_id = " & uid & ", ref_da_cambiare = 1, aggiornato = GETDATE() FROM reduit_clienti r LEFT JOIN users u ON u.ID = r.admin_user_id " & _
				"WHERE r.azienda_id = " & az )
			If e = "" Then
				msgOk = "Cambio del referente registrato: alla prossima passata della VPS (entro 15 minuti) il nuovo riceve l'invito e il vecchio viene tolto dall'organizzazione."
				Call IsLogDb2( LOG_MODIFICATO, "reduit", az, "cambio referente, nuovo " & uid )
			Else
				msgErr = e
			End If
		Case "annulla"
			' anche un'azienda attiva: la toglie solo dal portale (l'organizzazione in Reduit
			' resta com'e'; si elimina a mano dalla Console di amministrazione)
			If stato = "" Then msgErr = "Azienda non presente nell'elenco." : Exit Sub
			e = Rdp_Esegui( "DELETE FROM reduit_clienti WHERE azienda_id = " & az )
			If e = "" Then
				msgOk = "Azienda tolta dall'elenco: la VPS non la sincronizza pi&ugrave;."
				Call IsLogDb2( LOG_MODIFICATO, "reduit", az, "tolta dall'elenco (stato " & stato & ")" )
			Else
				msgErr = e
			End If
		Case Else
			msgErr = "Azione sconosciuta."
	End Select
End Sub

Sub Rdp_Amministratori()
	Dim msgOk, msgErr, rs, az, tok, nRighe
	tok = Rdp_Token()
	Call Rdp_GestisciPost( msgOk, msgErr )
	az = Rdp_Long( Request.QueryString( "az" ) )
	%>
	<% If msgOk <> "" Then %><div class="msg-ok"><%= msgOk %></div><% End If %>
	<% If msgErr <> "" Then %><div class="msg-ko"><%= msgErr %></div><% End If %>

	<div class="box">
		<h3>Aziende con R&eacute;duit</h3>
		<table class="t">
			<tr><th>Azienda</th><th>Stato</th><th>Referente</th><th>Richiesto</th><th>Ultima sincronizzazione</th><th>Voci</th><th>Messaggio</th><th></th></tr>
			<%
			nRighe = 0
			Set rs = Ismdb_Drecset( "SELECT r.*, " & Rdp_NomeSql() & " AS ragsoc, u.nome, u.cognome, u.email FROM reduit_clienti r INNER JOIN aziende az ON az.ID = r.azienda_id " & _
				"LEFT JOIN users u ON u.ID = r.admin_user_id ORDER BY 2" )
			Do While Not rs.EOF
				nRighe = nRighe + 1
				%>
				<tr>
					<td><b><%= Rdp_H( rs( "ragsoc" ) ) %></b></td>
					<td><%= Rdp_Stato( rs( "stato" ) ) %></td>
					<td><%= Rdp_H( Trim( rs( "nome" ) & " " & rs( "cognome" ) ) ) %><br><span class="g"><%= Rdp_H( rs( "email" ) ) %></span>
						<% If rs( "ref_da_cambiare" ) = True Then %><br><span class="st att">cambio in corso</span><% End If %>
						<% If rs( "stato" ) = "attivo" Then %><br><a href="<%= Rdp_Link( "&ref=" & rs( "azienda_id" ) ) %>#referente">cambia referente</a><% End If %></td>
					<td><%= Rdp_Data( rs( "richiesto" ) ) %></td>
					<td><%= Rdp_Data( rs( "sincronizzato" ) ) %></td>
					<td><%= Rdp_H( rs( "voci" ) ) %></td>
					<td class="g"><%= Rdp_H( rs( "messaggio" ) ) %></td>
					<td>
						<% If rs( "stato" ) = "attivo" Then %>
						<form method="post" action="<%= Rdp_Link( "" ) %>" style="margin:0;"
							  onsubmit="return confirm('Togliere questa azienda dall\'elenco?\nLa VPS smette di sincronizzare le password. L\'organizzazione in Reduit NON viene eliminata: se serve, eliminala a mano dalla Console di amministrazione.');">
							<input type="hidden" name="tok" value="<%= tok %>"><input type="hidden" name="rd_azione" value="annulla">
							<input type="hidden" name="az" value="<%= rs( "azienda_id" ) %>">
							<input type="submit" class="ArearisFormTableButton" value="Togli">
						</form>
						<% End If %>
						<% If rs( "stato" ) = "richiesto" Or rs( "stato" ) = "errore" Then %>
						<form method="post" action="<%= Rdp_Link( "" ) %>" style="margin:0;">
							<input type="hidden" name="tok" value="<%= tok %>"><input type="hidden" name="rd_azione" value="annulla">
							<input type="hidden" name="az" value="<%= rs( "azienda_id" ) %>">
							<input type="submit" class="ArearisFormTableButton" value="Annulla">
						</form>
						<% If rs( "stato" ) = "errore" Then %><a href="<%= Rdp_Link( "&az=" & rs( "azienda_id" ) ) %>">riprova</a><% End If %>
						<% End If %>
					</td>
				</tr>
				<%
				rs.MoveNext
			Loop
			rs.Close
			If nRighe = 0 Then
				%><tr><td colspan="8" class="g">Nessuna azienda ancora.</td></tr><%
			End If
			%>
		</table>
		<p class="g" style="margin:8px 0 0;">La VPS controlla le richieste ogni 15 minuti; nella stessa passata copia gli accessi del portale
		(Accessi remoti) nella raccolta <i>Servizio Infoservice</i> dell'organizzazione. Le voci aggiunte a mano in R&eacute;duit non vengono toccate.</p>
	</div>

	<%
	' (05/12/2026) cambio del referente di un'azienda attiva
	Dim ref, refNome
	ref = Rdp_Long( Request.QueryString( "ref" ) )
	If ref > 1 Then
		refNome = ""
		Set rs = Ismdb_Drecset( "SELECT " & Rdp_NomeSql() & " AS n FROM reduit_clienti r INNER JOIN aziende az ON az.ID = r.azienda_id WHERE r.stato = N'attivo' AND r.azienda_id = " & ref )
		If Not rs.EOF Then refNome = "" & rs( "n" )
		rs.Close
		If refNome <> "" Then
		%>
		<div class="box" id="referente">
			<h3>Cambia referente &middot; <%= Rdp_H( refNome ) %></h3>
			<form method="post" action="<%= Rdp_Link( "" ) %>" style="margin:0;"
				  onsubmit="return confirm('Cambio il referente?\nAlla prossima passata della VPS il nuovo referente riceve una EMAIL di invito da Reduit e quello di adesso viene tolto dall\'organizzazione (le sue password personali restano sue).');">
				<input type="hidden" name="tok" value="<%= tok %>"><input type="hidden" name="rd_azione" value="referente">
				<input type="hidden" name="az" value="<%= ref %>">
				Nuovo referente:
				<select name="uid">
					<%
					nRighe = 0
					Set rs = Ismdb_Drecset( Rdp_UtentiSql( ref ) & " ORDER BY U.cognome, U.nome" )
					Do While Not rs.EOF
						nRighe = nRighe + 1
						%><option value="<%= rs( "ID" ) %>"><%= Rdp_H( Trim( rs( "cognome" ) & " " & rs( "nome" ) ) & " - " & rs( "email" ) ) %></option><%
						rs.MoveNext
					Loop
					rs.Close
					%>
				</select>
				<% If nRighe > 0 Then %>
					<input type="submit" class="ArearisFormTableButton" value="Cambia">
				<% Else %>
					<span class="msg-ko" style="display:inline-block;">Nessun utente attivo con email in questa azienda: aggiungilo da Anagrafiche, Utenti.</span>
				<% End If %>
				<a href="<%= Rdp_Link( "" ) %>">annulla</a>
				<br><span class="g">Se il nuovo referente &egrave; gi&agrave; nell'organizzazione non riceve un altro invito; se quello di prima &egrave; gi&agrave; stato tolto a mano, la VPS aggiorna solo il portale.</span>
			</form>
		</div>
		<%
		End If
	End If
	%>

	<div class="box">
		<h3>Attiva R&eacute;duit per un'azienda</h3>
		<form method="get" action="Default.asp" style="margin:0 0 10px;">
			<input type="hidden" name="np" value="Area riservata"><input type="hidden" name="nsp" value="Reduit">
			1. Azienda:
			<select name="az" onchange="this.form.submit();">
				<option value="0">-- scegli --</option>
				<%
				Set rs = Ismdb_Drecset( "SELECT az.ID, " & Rdp_NomeSql() & " AS ragsoc FROM aziende az WHERE az.ID > 1 AND az.ID NOT IN (SELECT azienda_id FROM reduit_clienti WHERE stato IN (N'attivo', N'richiesto')) ORDER BY 2" )
				Do While Not rs.EOF
					%><option value="<%= rs( "ID" ) %>"<% If CLng( rs( "ID" ) ) = az Then Response.Write " selected" %>><%= Rdp_H( rs( "ragsoc" ) ) %></option><%
					rs.MoveNext
				Loop
				rs.Close
				%>
			</select>
			<noscript><input type="submit" value="Avanti" class="ArearisFormTableButton"></noscript>
		</form>
		<% If az > 1 Then %>
		<form method="post" action="<%= Rdp_Link( "" ) %>" style="margin:0;"
			  onsubmit="return confirm('Attivo Reduit per questa azienda?\nEntro 15 minuti il referente scelto riceve una EMAIL di invito da Reduit e le password degli accessi remoti del portale vengono copiate nella sua organizzazione (sola lettura).');">
			<input type="hidden" name="tok" value="<%= tok %>"><input type="hidden" name="rd_azione" value="attiva">
			<input type="hidden" name="az" value="<%= az %>">
			2. Referente (riceve l'invito, ruolo Utente, gestisce la raccolta Azienda):
			<select name="uid">
				<%
				nRighe = 0
				Set rs = Ismdb_Drecset( Rdp_UtentiSql( az ) & " ORDER BY U.cognome, U.nome" )
				Do While Not rs.EOF
					nRighe = nRighe + 1
					%><option value="<%= rs( "ID" ) %>"><%= Rdp_H( Trim( rs( "cognome" ) & " " & rs( "nome" ) ) & " - " & rs( "email" ) ) %></option><%
					rs.MoveNext
				Loop
				rs.Close
				%>
			</select>
			<% If nRighe > 0 Then %>
				<input type="submit" class="ArearisFormTableButton" value="Attiva">
			<% Else %>
				<span class="msg-ko" style="display:inline-block;">Nessun utente attivo con email in questa azienda: aggiungilo da Anagrafiche, Utenti.</span>
			<% End If %>
		</form>
		<% End If %>
	</div>
	<%
End Sub

'--------------------------------------------------------------------------
Sub Rdp_Pagina()
	Login_Check( UT_NORMALE )
	Call ContTitle( "R&eacute;duit - password" )
	Call Rdp_Prepara()
	Call Rdp_Stile()
	%><div class="rd"><%
	If Login_Almeno( UT_ADMIN ) Then
		Call Rdp_Amministratori()
		Call Rdp_Istruzioni()
	ElseIf Rdp_Long( Session( "Is_login_azienda_id" ) ) = 1 Then
		' tecnici Infoservice: vedono tutte le organizzazioni attive da Reduit
		Call Rdp_Istruzioni()
	Else
		Call Rdp_Cliente()
	End If
	%></div><%
End Sub
%>
