<%@LANGUAGE="VBSCRIPT" CODEPAGE="1252"%>
<!-- #include file="includes/inc-db.asp" -->
<script language="JScript" runat="server">
// --- lettura JSON (il corpo arriva solo dopo la verifica della firma) ---
function RD_Json(t) {
	var s = String(t);
	if (/^[\],:{}\s]*$/.test(s.replace(/\\(?:["\\\/bfnrt]|u[0-9a-fA-F]{4})/g, '@')
		.replace(/"[^"\\\n\r]*"|true|false|null|-?\d+(?:\.\d*)?(?:[eE][+\-]?\d+)?/g, ']')
		.replace(/(?:^|:|,)(?:\s*\[)+/g, ''))) {
		return eval('(' + s + ')');
	}
	return null;
}
function RD_Valido(t) { try { var o = RD_Json(t); return (o !== null && typeof o === 'object'); } catch (e) { return false; } }
function RD_OraUnix() { return Math.floor(new Date().getTime() / 1000); }
function RD_Campo(o, k) { if (o == null) return null; var v = o[k]; return (v === undefined) ? null : v; }
function RD_Testo(v) { return (v == null) ? '' : String(v); }
function RD_Vero(v) { return (v === true); }
</script>
<%
'--------------------------------------------------------------------------
' reduit-ponte.asp (04/12/2026) - ponte tra lo strumento reduit-cliente (VPS)
' e il database del portale, per il password manager Reduit.
'
' Stessa sicurezza di fortlink-ponte.asp, con segreti propri:
'   solo POST + HTTPS, solo dall'IP REDUIT_IP, firma HMAC-SHA256 con
'   REDUIT_SEGRETO (o REDUIT_SEGRETO_PREC durante il cambio) su
'     orario \n nonce \n azione \n corpo
'   header X-RD-Time, X-RD-Nonce, X-RD-Azione, X-RD-Firma; orario +-300 s,
'   nonce monouso (tabella fl_nonce, condivisa con FortLink). A chi non e'
'   autorizzato risponde 404.
' Le password degli accessi (accessi_remoti.pw_cifrata, chiave ACCESSI_CHIAVE)
' sono decifrate qui e mandate alla VPS cifrate di nuovo con la chiave di
' trasporto: AES-256-CBC, chiave = SHA-256 di REDUIT_TRASPORTO, formato
' t1$<IV base64>$<dati base64>. Ogni lettura finisce in accessi_log.
'
' Azioni:
'   richieste      aziende con Reduit da attivare (stato "richiesto")
'   esito          risultato della creazione dell'organizzazione
'   attivi         aziende con Reduit attivo
'   accessi        accessi remoti di un'azienda attiva (password cifrate per il trasporto)
'   sincronizzato  esito della sincronizzazione delle password
'--------------------------------------------------------------------------

Const RD_SOGLIA_S = 300
Const RD_INT = 3, RD_WSTR = 202, RD_IN = 1

Response.Buffer = True
Response.ContentType = "application/json"
Response.CharSet = "utf-8"

Dim rdIp, rdConn
rdIp = "" & Request.ServerVariables( "REMOTE_ADDR" )

Call RD_Principale()

'--------------------------------------------------------------------------
Sub RD_Principale()
	Dim corpo, orario, nonce, azione, firma, dati, risposta
	If UCase( Request.ServerVariables( "REQUEST_METHOD" ) ) <> "POST" Then RD_NonTrovato "metodo" : Exit Sub
	If LCase( "" & Request.ServerVariables( "HTTPS" ) ) <> "on" Then RD_NonTrovato "http" : Exit Sub
	If Len( Trim( Segreto( "REDUIT_SEGRETO" ) ) ) < 32 Then RD_NonTrovato "segreto non configurato" : Exit Sub
	If Len( Trim( Segreto( "REDUIT_TRASPORTO" ) ) ) < 32 Then RD_NonTrovato "chiave di trasporto non configurata" : Exit Sub
	If rdIp <> Trim( Segreto( "REDUIT_IP" ) ) Then RD_NonTrovato "ip " & rdIp : Exit Sub

	orario = "" & Request.ServerVariables( "HTTP_X_RD_TIME" )
	nonce = "" & Request.ServerVariables( "HTTP_X_RD_NONCE" )
	azione = LCase( "" & Request.ServerVariables( "HTTP_X_RD_AZIONE" ) )
	firma = LCase( "" & Request.ServerVariables( "HTTP_X_RD_FIRMA" ) )
	If Not IsNumeric( orario ) Or Len( nonce ) < 16 Or Len( nonce ) > 64 Or Len( firma ) <> 64 Then RD_NonTrovato "intestazioni" : Exit Sub
	If Abs( RD_OraUnix() - CDbl( orario ) ) > RD_SOGLIA_S Then RD_NonTrovato "orario" : Exit Sub
	If Request.TotalBytes > 65536 Then RD_NonTrovato "corpo troppo grande" : Exit Sub

	corpo = RD_LeggiCorpo()
	If Not RD_FirmaOk( orario & vbLf & nonce & vbLf & azione & vbLf & corpo, firma ) Then RD_NonTrovato "firma" : Exit Sub

	Randomize
	Set rdConn = Db_Apri()
	If Not RD_NonceNuovo( nonce ) Then RD_NonTrovato "nonce ripetuto" : Exit Sub
	If Not RD_Valido( corpo ) Then RD_Errore 400, "corpo non valido" : Exit Sub
	Set dati = RD_Json( corpo )
	Call RD_Prepara()

	Select Case azione
		Case "richieste" : risposta = RD_Richieste()
		Case "esito" : risposta = RD_Esito( dati )
		Case "attivi" : risposta = RD_Attivi()
		Case "accessi" : risposta = RD_Accessi( dati )
		Case "sincronizzato" : risposta = RD_Sincronizzato( dati )
		Case "referenti" : risposta = RD_Referenti()
		Case "utenti" : risposta = RD_Utenti( dati )
		Case "referente_esito" : risposta = RD_ReferenteEsito( dati )
		Case Else : RD_Errore 400, "azione sconosciuta" : Exit Sub
	End Select
	Response.Write risposta
	rdConn.Close
End Sub

'--------------------------------------------------------------------------
' TABELLA (uguale a quella della pagina Area riservata, Reduit)
'--------------------------------------------------------------------------
Sub RD_Prepara()
	rdConn.Execute "IF OBJECT_ID('reduit_clienti', 'U') IS NULL CREATE TABLE reduit_clienti (" & _
		"azienda_id int NOT NULL PRIMARY KEY, stato nvarchar(20) NOT NULL, admin_user_id int NULL, org_id nvarchar(40) NULL, " & _
		"messaggio nvarchar(400) NULL, richiesto datetime NULL, richiesto_da int NULL, aggiornato datetime NULL, " & _
		"sincronizzato datetime NULL, voci int NULL)", , 128
	' (05/12/2026) cambio del referente deciso nel portale
	rdConn.Execute "IF COL_LENGTH('reduit_clienti', 'ref_prec_email') IS NULL ALTER TABLE reduit_clienti ADD ref_prec_email nvarchar(200) NULL, ref_da_cambiare bit NULL", , 128
End Sub

' (05/12/2026) utenti del portale di un'azienda attiva (email e attivo): la VPS revoca
' in Reduit chi e' disattivato nel portale
Function RD_Utenti( d )
	Dim az, rs, s, primo, n
	az = RD_Long( RD_Campo( d, "azienda_id" ) )
	Set rs = RD_Leggi( "SELECT COUNT(*) AS n FROM reduit_clienti WHERE azienda_id = ? AND stato = N'attivo'", Array( RD_INT, 0, az ) )
	n = CLng( rs( "n" ) ) : rs.Close
	If n = 0 Then RD_Errore 404, "azienda non attiva" : Exit Function
	Set rs = RD_Leggi( "SELECT DISTINCT U.email, CASE WHEN ISNULL(U.attivo, 1) <> 0 THEN 1 ELSE 0 END AS attivo FROM users U LEFT JOIN sedi S ON S.ID = U.sede_id " & _
		"WHERE (U.azienda_id = ? OR S.azienda_id = ?) AND U.email LIKE '%_@_%'", Array( RD_INT, 0, az, RD_INT, 0, az ) )
	s = "" : primo = True
	Do While Not rs.EOF
		If Not primo Then s = s & ","
		s = s & "{""email"":" & RD_JStr( Trim( "" & rs( "email" ) ) ) & ",""attivo"":" & RD_Se( CLng( rs( "attivo" ) ) = 1, "true", "false" ) & "}"
		primo = False
		rs.MoveNext
	Loop
	rs.Close
	RD_Utenti = "{""utenti"":[" & s & "]}"
End Function

' cambi di referente da fare in Reduit
Function RD_Referenti()
	Dim rs, s, primo
	Set rs = RD_Leggi( "SELECT r.azienda_id, r.org_id, r.ref_prec_email, az.ragsoc, u.email FROM reduit_clienti r " & _
		"INNER JOIN aziende az ON az.ID = r.azienda_id INNER JOIN users u ON u.ID = r.admin_user_id " & _
		"WHERE r.stato = N'attivo' AND r.ref_da_cambiare = 1", Array() )
	s = "" : primo = True
	Do While Not rs.EOF
		If Not primo Then s = s & ","
		s = s & "{""azienda_id"":" & CLng( rs( "azienda_id" ) ) & ",""org_id"":" & RD_JStr( rs( "org_id" ) ) & _
			",""nome"":" & RD_JStr( Trim( "" & rs( "ragsoc" ) ) ) & ",""email"":" & RD_JStr( Trim( "" & rs( "email" ) ) ) & _
			",""email_prec"":" & RD_JStr( rs( "ref_prec_email" ) ) & "}"
		primo = False
		rs.MoveNext
	Loop
	rs.Close
	RD_Referenti = "{""referenti"":[" & s & "]}"
End Function

Function RD_ReferenteEsito( d )
	Dim az, msg
	az = RD_Long( RD_Campo( d, "azienda_id" ) )
	msg = Left( RD_Testo( RD_Campo( d, "messaggio" ) ), 400 )
	If RD_Vero( RD_Campo( d, "ok" ) ) Then
		Call RD_Esegui( "UPDATE reduit_clienti SET ref_da_cambiare = NULL, ref_prec_email = NULL, messaggio = ?, aggiornato = GETDATE() WHERE azienda_id = ?", _
			Array( RD_WSTR, 400, msg, RD_INT, 0, az ) )
	Else
		Call RD_Esegui( "UPDATE reduit_clienti SET messaggio = ?, aggiornato = GETDATE() WHERE azienda_id = ?", Array( RD_WSTR, 400, msg, RD_INT, 0, az ) )
	End If
	Call RD_Log( "reduit_referente", Left( "Reduit azienda " & az & ": " & msg, 200 ) )
	RD_ReferenteEsito = "{""ok"":true}"
End Function

'--------------------------------------------------------------------------
' AZIONI
'--------------------------------------------------------------------------
Function RD_Richieste()
	Dim rs, s, primo
	' nome dell'organizzazione in Reduit = ragione sociale completa (la vede anche il cliente);
	' il nome breve (ragsocB) si usa solo nelle pagine del portale
	Set rs = RD_Leggi( "SELECT r.azienda_id, az.ragsoc, u.email, u.nome, u.cognome FROM reduit_clienti r " & _
		"INNER JOIN aziende az ON az.ID = r.azienda_id LEFT JOIN users u ON u.ID = r.admin_user_id " & _
		"WHERE r.stato = N'richiesto' ORDER BY r.richiesto", Array() )
	s = "" : primo = True
	Do While Not rs.EOF
		If Not primo Then s = s & ","
		s = s & "{""azienda_id"":" & CLng( rs( "azienda_id" ) ) & ",""nome"":" & RD_JStr( Trim( "" & rs( "ragsoc" ) ) ) & _
			",""email"":" & RD_JStr( Trim( "" & rs( "email" ) ) ) & ",""referente"":" & RD_JStr( Trim( rs( "nome" ) & " " & rs( "cognome" ) ) ) & "}"
		primo = False
		rs.MoveNext
	Loop
	rs.Close
	RD_Richieste = "{""richieste"":[" & s & "]}"
End Function

Function RD_Esito( d )
	Dim az, stato, msg
	az = RD_Long( RD_Campo( d, "azienda_id" ) )
	msg = Left( RD_Testo( RD_Campo( d, "messaggio" ) ), 400 )
	If RD_Vero( RD_Campo( d, "ok" ) ) Then stato = "attivo" Else stato = "errore"
	Call RD_Esegui( "UPDATE reduit_clienti SET stato = ?, org_id = ?, messaggio = ?, aggiornato = GETDATE() WHERE azienda_id = ? AND stato = N'richiesto'", _
		Array( RD_WSTR, 20, stato, RD_WSTR, 40, Left( RD_Testo( RD_Campo( d, "org_id" ) ), 40 ), RD_WSTR, 400, msg, RD_INT, 0, az ) )
	Call RD_Log( "reduit_" & stato, Left( "Reduit azienda " & az & ": " & msg, 200 ) )
	RD_Esito = "{""ok"":true}"
End Function

Function RD_Attivi()
	Dim rs, s, primo
	Set rs = RD_Leggi( "SELECT r.azienda_id, r.org_id, az.ragsoc FROM reduit_clienti r INNER JOIN aziende az ON az.ID = r.azienda_id " & _
		"WHERE r.stato = N'attivo' ORDER BY r.azienda_id", Array() )
	s = "" : primo = True
	Do While Not rs.EOF
		If Not primo Then s = s & ","
		s = s & "{""azienda_id"":" & CLng( rs( "azienda_id" ) ) & ",""org_id"":" & RD_JStr( rs( "org_id" ) ) & _
			",""nome"":" & RD_JStr( Trim( "" & rs( "ragsoc" ) ) ) & "}"
		primo = False
		rs.MoveNext
	Loop
	rs.Close
	RD_Attivi = "{""attivi"":[" & s & "]}"
End Function

' accessi remoti di un'azienda con Reduit attivo; password ricifrate per il trasporto
Function RD_Accessi( d )
	Dim az, rs, s, primo, pw, errore, n, nErr
	az = RD_Long( RD_Campo( d, "azienda_id" ) )
	Set rs = RD_Leggi( "SELECT COUNT(*) AS n FROM reduit_clienti WHERE azienda_id = ? AND stato = N'attivo'", Array( RD_INT, 0, az ) )
	n = CLng( rs( "n" ) ) : rs.Close
	If n = 0 Then RD_Errore 404, "azienda non attiva" : Exit Function
	Set rs = RD_Leggi( "SELECT a.ID, a.tipo, a.etichetta, a.id_remoto, a.utente, a.pw_cifrata, a.note, a.attivo, s.ragsoc AS sede " & _
		"FROM accessi_remoti a LEFT JOIN sedi s ON s.ID = a.sede_id WHERE a.azienda_id = ? ORDER BY a.ID", Array( RD_INT, 0, az ) )
	s = "" : primo = True : n = 0 : nErr = 0
	Do While Not rs.EOF
		pw = RD_Decifra( "" & rs( "pw_cifrata" ), errore )
		If errore = "" And pw <> "" Then pw = RD_Trasporta( pw, errore )
		If errore <> "" Then nErr = nErr + 1 : pw = ""
		If Not primo Then s = s & ","
		s = s & "{""id"":" & CLng( rs( "ID" ) ) & ",""tipo"":" & RD_JStr( rs( "tipo" ) ) & ",""etichetta"":" & RD_JStr( rs( "etichetta" ) ) & _
			",""id_remoto"":" & RD_JStr( rs( "id_remoto" ) ) & ",""utente"":" & RD_JStr( rs( "utente" ) ) & ",""pw"":" & RD_JStr( pw ) & _
			",""note"":" & RD_JStr( rs( "note" ) ) & ",""sede"":" & RD_JStr( rs( "sede" ) ) & _
			",""attivo"":" & RD_Se( RD_Attivo( rs( "attivo" ) ), "true", "false" ) & ",""errore"":" & RD_JStr( errore ) & "}"
		primo = False
		n = n + 1
		rs.MoveNext
	Loop
	rs.Close
	Call RD_Log( "reduit_lettura", "Reduit azienda " & az & ": " & n & " accessi letti per la sincronizzazione" & RD_Se( nErr > 0, ", " & nErr & " non decifrabili", "" ) )
	RD_Accessi = "{""accessi"":[" & s & "]}"
End Function

Function RD_Sincronizzato( d )
	Dim az
	az = RD_Long( RD_Campo( d, "azienda_id" ) )
	Call RD_Esegui( "UPDATE reduit_clienti SET sincronizzato = GETDATE(), voci = ?, messaggio = ? WHERE azienda_id = ? AND stato = N'attivo'", _
		Array( RD_INT, 0, RD_Long( RD_Campo( d, "voci" ) ), RD_WSTR, 400, Left( RD_Testo( RD_Campo( d, "messaggio" ) ), 400 ), RD_INT, 0, az ) )
	RD_Sincronizzato = "{""ok"":true}"
End Function

'--------------------------------------------------------------------------
' CIFRATURA
'--------------------------------------------------------------------------
Function RD_Aes()
	Dim aes
	Set aes = Server.CreateObject( "System.Security.Cryptography.RijndaelManaged" )
	aes.KeySize = 256 : aes.BlockSize = 128 : aes.Mode = 1 : aes.Padding = 2
	Set RD_Aes = aes
End Function

Function RD_B64( dati )
	Dim xml, n
	Set xml = Server.CreateObject( "MSXML2.DOMDocument" )
	Set n = xml.createElement( "x" )
	n.dataType = "bin.base64" : n.nodeTypedValue = dati
	RD_B64 = Replace( Replace( n.text, vbLf, "" ), vbCr, "" )
End Function

Function RD_DaB64( s )
	Dim xml, n
	Set xml = Server.CreateObject( "MSXML2.DOMDocument" )
	Set n = xml.createElement( "x" )
	n.dataType = "bin.base64" : n.text = "" & s
	RD_DaB64 = n.nodeTypedValue
End Function

' come Ac_Decifra (includes/inc-accessi.asp), senza mai creare la chiave
Function RD_Decifra( valore, ByRef errore )
	Dim v, parti, k, aes, enc, d, cb, pb
	RD_Decifra = "" : errore = ""
	v = "" & valore
	If v = "" Then Exit Function
	If Left( v, 3 ) <> "a1$" Then RD_Decifra = v : Exit Function
	parti = Split( v, "$" )
	If UBound( parti ) <> 2 Then errore = "valore cifrato non valido" : Exit Function
	k = Trim( Segreto( "ACCESSI_CHIAVE" ) )
	If k = "" Then errore = "manca ACCESSI_CHIAVE" : Exit Function
	On Error Resume Next
	Set aes = RD_Aes()
	Set enc = Server.CreateObject( "System.Text.UTF8Encoding" )
	cb = RD_DaB64( parti( 2 ) )
	Set d = aes.CreateDecryptor_2( ( RD_DaB64( k ) ), ( RD_DaB64( parti( 1 ) ) ) )
	pb = d.TransformFinalBlock( ( cb ), 0, LenB( cb ) )
	If Err.Number = 0 Then RD_Decifra = enc.GetString( ( pb ) )
	If Err.Number <> 0 Then errore = "decifratura non riuscita"
	Err.Clear
	On Error Goto 0
End Function

' testo -> t1$iv$dati con la chiave di trasporto (SHA-256 di REDUIT_TRASPORTO)
Function RD_Trasporta( testo, ByRef errore )
	Dim enc, sha, k, aes, iv, pb, d, cb
	RD_Trasporta = "" : errore = ""
	On Error Resume Next
	Set enc = Server.CreateObject( "System.Text.UTF8Encoding" )
	Set sha = Server.CreateObject( "System.Security.Cryptography.SHA256Managed" )
	k = sha.ComputeHash_2( ( enc.GetBytes_4( Trim( Segreto( "REDUIT_TRASPORTO" ) ) ) ) )
	Set aes = RD_Aes()
	aes.GenerateIV()
	iv = aes.IV
	pb = enc.GetBytes_4( "" & testo )
	Set d = aes.CreateEncryptor_2( ( k ), ( iv ) )
	cb = d.TransformFinalBlock( ( pb ), 0, LenB( pb ) )
	If Err.Number = 0 Then RD_Trasporta = "t1$" & RD_B64( iv ) & "$" & RD_B64( cb )
	If Err.Number <> 0 Then errore = "cifratura per il trasporto non riuscita"
	Err.Clear
	On Error Goto 0
End Function

'--------------------------------------------------------------------------
' SUPPORTO (come fortlink-ponte.asp)
'--------------------------------------------------------------------------
Sub RD_Log( azione, dettaglio )
	On Error Resume Next
	Call RD_Esegui( "INSERT INTO accessi_log (quando, user_id, accesso_id, azione, dettaglio, ip) VALUES (GETDATE(), NULL, NULL, ?, ?, ?)", _
		Array( RD_WSTR, 40, Left( azione, 40 ), RD_WSTR, 200, Left( dettaglio, 200 ), RD_WSTR, 50, Left( rdIp, 50 ) ) )
	Err.Clear
	On Error Goto 0
End Sub

Function RD_Comando( sql, p )
	Dim cmd, i
	Set cmd = Server.CreateObject( "ADODB.Command" )
	Set cmd.ActiveConnection = rdConn
	cmd.CommandText = sql
	cmd.CommandType = 1
	For i = 0 To UBound( p ) Step 3
		cmd.Parameters.Append cmd.CreateParameter( "p" & i, p( i ), RD_IN, p( i + 1 ), p( i + 2 ) )
	Next
	Set RD_Comando = cmd
End Function

Function RD_Leggi( sql, p )
	Set RD_Leggi = RD_Comando( sql, p ).Execute()
End Function

Sub RD_Esegui( sql, p )
	RD_Comando( sql, p ).Execute , , 128
End Sub

Function RD_NonceNuovo( nonce )
	rdConn.Execute "IF OBJECT_ID('fl_nonce', 'U') IS NULL CREATE TABLE fl_nonce (nonce nvarchar(64) NOT NULL PRIMARY KEY, quando datetime NOT NULL)", , 128
	If Int( Rnd * 50 ) = 0 Then rdConn.Execute "DELETE FROM fl_nonce WHERE quando < DATEADD(hour, -1, GETDATE())", , 128
	On Error Resume Next
	Call RD_Esegui( "INSERT INTO fl_nonce (nonce, quando) VALUES (?, GETDATE())", Array( RD_WSTR, 64, "rd-" & Left( nonce, 61 ) ) )
	RD_NonceNuovo = ( Err.Number = 0 )
	Err.Clear
	On Error Goto 0
End Function

Function RD_FirmaOk( messaggio, firma )
	Dim s, chiave
	RD_FirmaOk = False
	For Each s In Array( "REDUIT_SEGRETO", "REDUIT_SEGRETO_PREC" )
		chiave = Trim( Segreto( s ) )
		If Len( chiave ) >= 32 Then
			If RD_Uguali( RD_Hmac( chiave, messaggio ), firma ) Then RD_FirmaOk = True
		End If
	Next
End Function

Function RD_Hmac( chiave, testo )
	Dim enc, h
	Set enc = Server.CreateObject( "System.Text.UTF8Encoding" )
	Set h = Server.CreateObject( "System.Security.Cryptography.HMACSHA256" )
	h.Key = enc.GetBytes_4( chiave )
	RD_Hmac = RD_Hex( h.ComputeHash_2( ( enc.GetBytes_4( testo ) ) ) )
End Function

Function RD_Uguali( a, b )
	Dim i, diff
	RD_Uguali = False
	If Len( a ) <> Len( b ) Then Exit Function
	diff = 0
	For i = 1 To Len( a )
		diff = diff Or ( AscW( Mid( a, i, 1 ) ) Xor AscW( Mid( b, i, 1 ) ) )
	Next
	RD_Uguali = ( diff = 0 )
End Function

Function RD_Hex( b )
	Dim xml, n
	Set xml = Server.CreateObject( "MSXML2.DOMDocument" )
	Set n = xml.createElement( "x" )
	n.dataType = "bin.hex" : n.nodeTypedValue = b
	RD_Hex = LCase( n.text )
End Function

Function RD_LeggiCorpo()
	Dim st
	RD_LeggiCorpo = ""
	If Request.TotalBytes = 0 Then Exit Function
	Set st = Server.CreateObject( "ADODB.Stream" )
	st.Type = 1 : st.Open
	st.Write Request.BinaryRead( Request.TotalBytes )
	st.Position = 0 : st.Type = 2 : st.Charset = "utf-8"
	RD_LeggiCorpo = st.ReadText
	st.Close
End Function

Function RD_Long( v )
	RD_Long = 0
	If IsNumeric( "" & v ) And "" & v <> "" Then RD_Long = CLng( v )
End Function

' NULL vale come attivo (come nella pagina Accessi, dove solo 0 e' disattivato)
Function RD_Attivo( v )
	RD_Attivo = True
	If Not IsNull( v ) Then
		If v = False Then RD_Attivo = False
	End If
End Function

Function RD_Se( c, a, b )
	If c Then RD_Se = a Else RD_Se = b
End Function

Function RD_JStr( v )
	Dim s, i, c, r
	If IsNull( v ) Then RD_JStr = "null" : Exit Function
	s = "" & v : r = ""
	For i = 1 To Len( s )
		c = Mid( s, i, 1 )
		Select Case AscW( c )
			Case 34 : r = r & "\"""
			Case 92 : r = r & "\\"
			Case 10 : r = r & "\n"
			Case 13 : r = r & "\r"
			Case 9 : r = r & "\t"
			Case Else
				If AscW( c ) < 32 Or AscW( c ) > 126 Then r = r & "\u" & Right( "000" & Hex( AscW( c ) And &HFFFF& ), 4 ) Else r = r & c
		End Select
	Next
	RD_JStr = """" & r & """"
End Function

Sub RD_NonTrovato( motivo )
	Response.Clear
	Response.Status = "404 Not Found"
	Response.ContentType = "text/plain"
	Response.Write "Not Found"
	If rdIp = Trim( Segreto( "REDUIT_IP" ) ) Or motivo = "firma" Then
		On Error Resume Next
		If Not IsObject( rdConn ) Then Set rdConn = Db_Apri()
		Call RD_Log( "reduit_ponte", "rifiutata: " & motivo )
		Err.Clear
		On Error Goto 0
	End If
End Sub

Sub RD_Errore( stato, messaggio )
	Response.Clear
	Response.Status = stato & " Errore"
	Response.Write "{""error"":" & RD_JStr( messaggio ) & "}"
End Sub
%>
