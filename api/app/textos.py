"""Traducciones de la API. Clave: el texto en español. Valor: (inglés, portugués)."""

TEXTOS: dict[str, tuple[str, str]] = {
    '{nuevos} nuevos, {actualizados} actualizados':
        ('{nuevos} new, {actualizados} updated',
         '{nuevos} novos, {actualizados} atualizados'),
    'No se pudo consultar la fuente':
        ('The source could not be queried',
         'Não foi possível consultar a fonte'),
    'No es un identificador CVE válido':
        ('That is not a valid CVE identifier',
         'Não é um identificador CVE válido'),
    "'{nombre}' tiene que ser texto":
        ("'{nombre}' must be text",
         "'{nombre}' precisa ser texto"),
    "'{nombre}' supera los {n} caracteres":
        ("'{nombre}' is longer than {n} characters",
         "'{nombre}' passa de {n} caracteres"),
    "'{nombre}' tiene caracteres de control":
        ("'{nombre}' contains control characters",
         "'{nombre}' tem caracteres de controle"),
    "Falta '{nombre}'":
        ("'{nombre}' is missing",
         "Falta '{nombre}'"),
    'La fecha del inventario está en el futuro':
        ('The inventory date is in the future',
         'A data do inventário está no futuro'),
    'El archivo no es de texto':
        ('The file is not a text file',
         'O arquivo não é de texto'),
    'El archivo no tiene equipos':
        ('The file has no computers',
         'O arquivo não tem computadores'),
    'El JSON tiene que ser un equipo con: {campos}':
        ('The JSON must be one computer with: {campos}',
         'O JSON precisa ser um computador com: {campos}'),
    "'programas' tiene que ser una lista de hasta {n}":
        ("'programas' must be a list of up to {n}",
         "'programas' precisa ser uma lista de até {n}"),
    "'paquetes' tiene que ser una lista de hasta {n} pares [paquete, versión]":
        ("'paquetes' must be a list of up to {n} [package, version] pairs",
         "'paquetes' precisa ser uma lista de até {n} pares [pacote, versão]"),
    "'avisos' tiene que ser una lista corta de textos":
        ("'avisos' must be a short list of texts",
         "'avisos' precisa ser uma lista curta de textos"),
    'Se pasaría de {n} equipos por empresa: no se cargó nada':
        ('This would exceed {n} computers per company: nothing was loaded',
         'Passaria de {n} computadores por empresa: nada foi carregado'),
    'La fecha no tiene el formato AAAA-MM-DD':
        ('The date is not in YYYY-MM-DD format',
         'A data não está no formato AAAA-MM-DD'),
    'Hay versión u origen pero falta el nombre del programa':
        ('There is a version or origin but the program name is missing',
         'Há versão ou origem, mas falta o nome do programa'),
    'El archivo no está en UTF-8':
        ('The file is not UTF-8',
         'O arquivo não está em UTF-8'),
    'La primera fila tiene que ser: {columnas} y, si se quiere, fecha_inventario y compilacion':
        ('The first row must be: {columnas} and, optionally, fecha_inventario and compilacion',
         'A primeira linha precisa ser: {columnas} e, se quiser, fecha_inventario e compilacion'),
    'El CSV está mal formado cerca de la línea {linea}':
        ('The CSV is malformed near line {linea}',
         'O CSV está mal formado perto da linha {linea}'),
    'El JSON está mal formado':
        ('The JSON is malformed',
         'O JSON está mal formado'),
    "El programa {n} tiene que tener 'programa' y, si hay, 'version' y 'origen'":
        ("Program {n} must have 'programa' and, if any, 'version' and 'origen'",
         "O programa {n} precisa ter 'programa' e, se houver, 'version' e 'origen'"),
    "Hay más de {n} versiones distintas de '{nombre}': no se cargó nada":
        ("There are more than {n} different versions of '{nombre}': nothing was loaded",
         "Há mais de {n} versões diferentes de '{nombre}': nada foi carregado"),
    'No se reconoce el sistema o su versión':
        ('The system or its version is not recognized',
         'O sistema ou a versão não é reconhecido'),
    '(sin programas)':
        ('(no programs)',
         '(sem programas)'),
    'El equipo no trae programas':
        ('The computer lists no programs',
         'O computador não traz programas'),
    '(aviso del script)':
        ('(script warning)',
         '(aviso do script)'),
    'El mismo identificador aparece con datos de equipo distintos':
        ('The same identifier appears with different computer data',
         'O mesmo identificador aparece com dados de computador diferentes'),
    'La fila {n} no dice de qué equipo es: no se cargó nada':
        ('Row {n} does not say which computer it belongs to: nothing was loaded',
         'A linha {n} não diz de qual computador é: nada foi carregado'),
    'La línea {linea} tiene {hay} columnas y van {van}: no se cargó nada':
        ('Line {linea} has {hay} columns instead of {van}: nothing was loaded',
         'A linha {linea} tem {hay} colunas e deveriam ser {van}: nada foi carregado'),
    'El archivo supera las {n} filas':
        ('The file has more than {n} rows',
         'O arquivo passa de {n} linhas'),
    '(vacío)':
        ('(empty)',
         '(vazio)'),
    'Programa no reconocido':
        ('Program not recognized',
         'Programa não reconhecido'),
    'Falta la versión':
        ('The version is missing',
         'Falta a versão'),
    'No se puede leer la versión':
        ('The version cannot be read',
         'Não é possível ler a versão'),
    'Falta cómo se instaló (distribución o fabricante)':
        ('How it was installed is missing (distribution or vendor)',
         'Falta como foi instalado (distribuição ou fabricante)'),
    'El código no es correcto o venció.':
        ('The code is wrong or has expired.',
         'O código está errado ou venceu.'),
    'entrar desde un navegador nuevo':
        ('signing in from a new browser',
         'entrar a partir de um navegador novo'),
    'cambiar tu clave olvidada':
        ('resetting your forgotten password',
         'redefinir sua senha esquecida'),
    'cambiar tu clave':
        ('changing your password',
         'trocar sua senha'),
    'usar este correo en tu cuenta':
        ('using this email on your account',
         'usar este e-mail na sua conta'),
    'Argos: tu código':
        ('Argos: your code',
         'Argos: seu código'),
    'Tu código para {para} es {codigo}. Vale {minutos} minutos.\nSi no fuiste vos, no lo compartas y cambiá tu clave.':
        ("Your code for {para} is {codigo}. It is valid for {minutos} minutes.\nIf this wasn't you, don't share it and change your password.",
         'Seu código para {para} é {codigo}. Vale por {minutos} minutos.\nSe não foi você, não compartilhe e troque sua senha.'),
    'Ya se mandaron varios códigos. Esperá 15 minutos.':
        ('Several codes have already been sent. Wait 15 minutes.',
         'Vários códigos já foram enviados. Espere 15 minutos.'),
    'No se pudo mandar el correo. Probá más tarde.':
        ('The email could not be sent. Try again later.',
         'Não foi possível enviar o e-mail. Tente mais tarde.'),
    'No hay información sobre el tipo de falla.':
        ('There is no information about the type of flaw.',
         'Não há informação sobre o tipo de falha.'),
    'Ya se usó en ataques reales, según CISA KEV.':
        ('It has already been used in real attacks, according to CISA KEV.',
         'Já foi usada em ataques reais, segundo o CISA KEV.'),
    'CISA informa que se usó en ataques de ransomware: los archivos podrían quedar cifrados y podrían pedir un rescate.':
        ('CISA reports it was used in ransomware attacks: files could be encrypted and a ransom could be demanded.',
         'A CISA informa que foi usada em ataques de ransomware: os arquivos poderiam ser criptografados e poderiam pedir um resgate.'),
    ' en {distro} {version} (paquete {paquete})':
        (' on {distro} {version} (package {paquete})',
         ' no {distro} {version} (pacote {paquete})'),
    'Actualizar a {v} o posterior':
        ('Update to {v} or later',
         'Atualizar para {v} ou posterior'),
    'Argos no tiene reglas para saber qué versiones afecta':
        ('Argos has no rules to know which versions are affected',
         'O Argos não tem regras para saber quais versões são afetadas'),
    'No hay equipos cargados':
        ('No computers have been loaded',
         'Não há computadores carregados'),
    '{n} equipos sin poder confirmar':
        ('{n} computers could not be confirmed',
         '{n} computadores sem confirmação'),
    'Actualizar a una versión posterior a {v}':
        ('Update to a version later than {v}',
         'Atualizar para uma versão posterior a {v}'),
    'Paquete {paquete} en {distro} {version}':
        ('Package {paquete} on {distro} {version}',
         'Pacote {paquete} no {distro} {version}'),
    '{sistema}, compilación {c}':
        ('{sistema}, build {c}',
         '{sistema}, compilação {c}'),
    ' (rama clásica)':
        (' (classic branch)',
         ' (versão clássica)'),
    'No está afectado':
        ('Not affected',
         'Não é afetado'),
    'Sin corrección publicada':
        ('No fix published',
         'Sem correção publicada'),
    'La fuente no dice qué versión la corrige':
        ('The source does not say which version fixes it',
         'A fonte não diz qual versão corrige'),
    ' o ':
        (' or ',
         ' ou '),
    '¿Necesitás ayuda? Escribí a {soporte}':
        ('Need help? Write to {soporte}',
         'Precisa de ajuda? Escreva para {soporte}'),
    'No se pudo mandar el correo':
        ('The email could not be sent',
         'Não foi possível enviar o e-mail'),
    'El correo no es válido':
        ('The email address is not valid',
         'O e-mail não é válido'),
    'La clave tiene que tener entre {a} y {b} caracteres':
        ('The password must be between {a} and {b} characters',
         'A senha precisa ter entre {a} e {b} caracteres'),
    'Falta el nombre o no es válido':
        ('The name is missing or not valid',
         'Falta o nome ou não é válido'),
    'El rol tiene que ser administrador o lectura':
        ('The role must be administrador or lectura',
         'A função precisa ser administrador ou lectura'),
    'Ya hay una cuenta con ese correo':
        ('There is already an account with that email',
         'Já existe uma conta com esse e-mail'),
    'No hay nada que cambiar':
        ('There is nothing to change',
         'Não há nada para alterar'),
    'El pedido es demasiado grande':
        ('The request is too large',
         'O pedido é grande demais'),
    '{sistema} {version} ya no tiene soporte: sus avisos pueden estar incompletos':
        ('{sistema} {version} is no longer supported: its advisories may be incomplete',
         '{sistema} {version} não tem mais suporte: os avisos podem estar incompletos'),
    '{sistema} {version} no publica avisos de este paquete desde {ultimo}':
        ('{sistema} {version} has not published advisories for this package since {ultimo}',
         '{sistema} {version} não publica avisos deste pacote desde {ultimo}'),
    'No se sabe en qué sistema está instalado':
        ('It is unknown which system it is installed on',
         'Não se sabe em qual sistema está instalado'),
    'Adobe Acrobat Reader solo se evalúa en Windows':
        ('Adobe Acrobat Reader is only evaluated on Windows',
         'O Adobe Acrobat Reader só é avaliado no Windows'),
    'No se sabe cómo se instaló (distribución o fabricante)':
        ('It is unknown how it was installed (distribution or vendor)',
         'Não se sabe como foi instalado (distribuição ou fabricante)'),
    'No hay datos de avisos para {sistema} {version}':
        ('There is no advisory data for {sistema} {version}',
         'Não há dados de avisos para {sistema} {version}'),
    'No se reconoce el paquete de la distribución':
        ('The distribution package is not recognized',
         'O pacote da distribuição não é reconhecido'),
    'Es el paquete puente a snap: falta la versión del snap':
        ('This is the snap transition package: the snap version is missing',
         'É o pacote de transição para snap: falta a versão do snap'),
    'Office {n} terminó su soporte el {fecha}':
        ('Office {n} support ended on {fecha}',
         'O suporte do Office {n} terminou em {fecha}'),
    'Falta la versión instalada':
        ('The installed version is missing',
         'Falta a versão instalada'),
    'Fuente sin actualizar: {fuente}':
        ('Source not up to date: {fuente}',
         'Fonte desatualizada: {fuente}'),
    '{n} CVE con datos insuficientes para esta versión':
        ('{n} CVEs with insufficient data for this version',
         '{n} CVEs com dados insuficientes para esta versão'),
    "No se puede leer la versión '{v}'":
        ("The version '{v}' cannot be read",
         "Não é possível ler a versão '{v}'"),
    'No se sabe si alguna está en CISA KEV':
        ('It is unknown whether any of them is in CISA KEV',
         'Não se sabe se alguma está no CISA KEV'),
    'No hay datos cargados para este programa':
        ('There is no data loaded for this program',
         'Não há dados carregados para este programa'),
    '(sin versión)':
        ('(no version)',
         '(sem versão)'),
    'Content-Type tiene que ser text/csv o application/json':
        ('Content-Type must be text/csv or application/json',
         'Content-Type precisa ser text/csv ou application/json'),
    'Pidió actualizar las fuentes':
        ('Requested a source update',
         'Pediu a atualização das fontes'),
    'No existe el programa':
        ('The program does not exist',
         'O programa não existe'),
    'No existe el equipo':
        ('The computer does not exist',
         'O computador não existe'),
    'Renombró un equipo':
        ('Renamed a computer',
         'Renomeou um computador'),
    'Borró un equipo':
        ('Deleted a computer',
         'Excluiu um computador'),
    'No existe el grupo':
        ('The group does not exist',
         'O grupo não existe'),
    'No existe el reporte':
        ('The report does not exist',
         'O relatório não existe'),
    'Cargó equipos':
        ('Loaded computers',
         'Carregou computadores'),
    'El archivo supera los 5 MB':
        ('The file is larger than 5 MB',
         'O arquivo passa de 5 MB'),
    'Toda la empresa':
        ('Whole company',
         'Empresa inteira'),
    'Resumen para dirección':
        ('Management summary',
         'Resumo para a diretoria'),
    'Peligros priorizados':
        ('Prioritized risks',
         'Perigos priorizados'),
    'Detalle por equipo':
        ('Detail by computer',
         'Detalhe por computador'),
    'Falla usada en ataques':
        ('Flaw used in attacks',
         'Falha usada em ataques'),
    'Desactualizado':
        ('Outdated',
         'Desatualizado'),
    'No lo sé':
        ("I don't know",
         'Não sei'),
    'Sin fallas conocidas':
        ('No known flaws',
         'Sem falhas conhecidas'),
    'Sin fallas conocidas en los programas evaluados.':
        ('No known flaws in the programs evaluated.',
         'Sem falhas conhecidas nos programas avaliados.'),
    'sin dato':
        ('no data',
         'sem dado'),
    '1 equipo':
        ('1 computer',
         '1 computador'),
    '{n} equipos':
        ('{n} computers',
         '{n} computadores'),
    'No hay equipos cargados: no se sabe cómo está.':
        ('No computers have been loaded: its state is unknown.',
         'Não há computadores carregados: não se sabe como está.'),
    '{n} de {equipos} con fallas que ya se usan en ataques.':
        ('{n} of {equipos} with flaws already used in attacks.',
         '{n} de {equipos} com falhas já usadas em ataques.'),
    '{n} de {equipos} con programas desactualizados.':
        ('{n} of {equipos} with outdated programs.',
         '{n} de {equipos} com programas desatualizados.'),
    'No se sabe cómo está {n} de {equipos}.':
        ('The state of {n} of {equipos} is unknown.',
         'Não se sabe como está {n} de {equipos}.'),
    'No se sabe cómo están {n} de {equipos}.':
        ('The state of {n} of {equipos} is unknown.',
         'Não se sabe como estão {n} de {equipos}.'),
    'Demasiados intentos. Probá de nuevo en 15 minutos.':
        ('Too many attempts. Try again in 15 minutes.',
         'Tentativas demais. Tente de novo em 15 minutos.'),
    'Falta el comprobante de la sesión: recargá la página':
        ('The session token is missing: reload the page',
         'Falta o comprovante da sessão: recarregue a página'),
    'Hay que entrar de nuevo':
        ('Please sign in again',
         'É preciso entrar de novo'),
    'Primero cambiá la clave provisoria':
        ('Change the temporary password first',
         'Primeiro troque a senha provisória'),
    'Solo un administrador puede hacer esto':
        ('Only an administrator can do this',
         'Só um administrador pode fazer isso'),
    'Content-Type tiene que ser application/json':
        ('Content-Type must be application/json',
         'Content-Type precisa ser application/json'),
    'El correo o la clave no son correctos':
        ('The email or password is not correct',
         'O e-mail ou a senha não estão corretos'),
    'No disponible: falta configurar el correo. Pedile al administrador que restablezca tu clave.':
        ('Unavailable: email is not configured. Ask your administrator to reset your password.',
         'Indisponível: falta configurar o e-mail. Peça ao administrador que redefina sua senha.'),
    'Recuperó su clave':
        ('Recovered their password',
         'Recuperou a senha'),
    'La clave actual no es correcta':
        ('The current password is not correct',
         'A senha atual não está correta'),
    'La clave nueva tiene que ser distinta':
        ('The new password must be different',
         'A nova senha precisa ser diferente'),
    'Cambió su clave':
        ('Changed their password',
         'Trocou a senha'),
    'No disponible: falta configurar el correo':
        ('Unavailable: email is not configured',
         'Indisponível: falta configurar o e-mail'),
    'Ese ya es tu correo':
        ('That is already your email',
         'Esse já é o seu e-mail'),
    'Argos: cambiaron el correo de tu cuenta':
        ('Argos: your account email was changed',
         'Argos: o e-mail da sua conta foi alterado'),
    'Tu cuenta ahora usa {nuevo}. Si no fuiste vos, avisá al administrador.':
        ("Your account now uses {nuevo}. If this wasn't you, tell your administrator.",
         'Sua conta agora usa {nuevo}. Se não foi você, avise o administrador.'),
    'No podés cambiar tu propia cuenta: que lo haga otro administrador':
        ('You cannot change your own account: ask another administrator',
         'Você não pode alterar a própria conta: peça a outro administrador'),
    'Restableció una clave':
        ('Reset a password',
         'Redefiniu uma senha'),
    'Hay que entrar':
        ('You need to sign in',
         'É preciso entrar'),
    'Cambió su correo':
        ('Changed their email',
         'Trocou o e-mail'),
    'Creó un usuario':
        ('Created a user',
         'Criou um usuário'),
    'No existe la cuenta':
        ('The account does not exist',
         'A conta não existe'),
    'Reactivó un usuario':
        ('Reactivated a user',
         'Reativou um usuário'),
    'Desactivó un usuario':
        ('Deactivated a user',
         'Desativou um usuário'),
    'Sistema sin dato':
        ('Unknown system',
         'Sistema sem dado'),
    'No se sabe qué kernel está en uso':
        ('It is unknown which kernel is in use',
         'Não se sabe qual kernel está em uso'),
    '{n} avisos con versiones que no se pueden comparar':
        ('{n} advisories with versions that cannot be compared',
         '{n} avisos com versões que não podem ser comparadas'),
    'No hay avisos cargados para {nombre}':
        ('There are no advisories loaded for {nombre}',
         'Não há avisos carregados para {nombre}'),
    'El inventario no trae el número de revisión de Windows':
        ('The inventory does not include the Windows revision number',
         'O inventário não traz o número de revisão do Windows'),
    'El inventario no trae los paquetes del sistema':
        ('The inventory does not include the system packages',
         'O inventário não traz os pacotes do sistema'),
    'Sistema sin soporte: puede haber fallas sin publicar':
        ('Unsupported system: there may be unpublished flaws',
         'Sistema sem suporte: pode haver falhas não publicadas'),
    'No hay parches cargados para la compilación {c}':
        ('There are no patches loaded for build {c}',
         'Não há correções carregadas para a compilação {c}'),
    'Microsoft no publica parches para esta compilación desde {ultima}':
        ('Microsoft has not published patches for this build since {ultima}',
         'A Microsoft não publica correções para esta compilação desde {ultima}'),
    'Red Hat solo publica acá lo ya corregido: las fallas sin corrección no se conocen':
        ('Red Hat only publishes fixed flaws here: unfixed ones are unknown',
         'A Red Hat só publica aqui o que já foi corrigido: as falhas sem correção não são conhecidas'),
    'El registro no está disponible: falta configurar el correo':
        ('Sign-up is unavailable: email is not configured',
         'O cadastro está indisponível: falta configurar o e-mail'),
    'Ya hay una empresa con ese nombre. Si es la tuya, pedile la cuenta a su administrador; si no, usá otro nombre.':
        ('There is already a company with that name. If it is yours, ask its administrator for an account; otherwise use another name.',
         'Já existe uma empresa com esse nome. Se for a sua, peça a conta ao administrador; se não, use outro nome.'),
    'Completá tu nombre y el de la empresa':
        ('Enter your name and the company name',
         'Preencha seu nome e o da empresa'),
    'El código no es correcto o venció. Pedí uno nuevo.':
        ('The code is wrong or has expired. Request a new one.',
         'O código está errado ou venceu. Peça um novo.'),
    'Demasiados pedidos. Probá de nuevo en 15 minutos.':
        ('Too many requests. Try again in 15 minutes.',
         'Pedidos demais. Tente de novo em 15 minutos.'),
    'Argos: ya tenés una cuenta':
        ('Argos: you already have an account',
         'Argos: você já tem uma conta'),
    'Alguien quiso crear una cuenta en Argos con este correo, que ya tiene una.\nSi no fuiste vos, no hace falta que hagas nada.':
        ("Someone tried to create an Argos account with this email, which already has one.\nIf this wasn't you, you don't need to do anything.",
         'Alguém tentou criar uma conta no Argos com este e-mail, que já tem uma.\nSe não foi você, não precisa fazer nada.'),
    'Argos: tu código de confirmación':
        ('Argos: your confirmation code',
         'Argos: seu código de confirmação'),
    'Tu código es {codigo}. Vale {minutos} minutos.\nSi no estás creando una cuenta en Argos, ignorá este correo.':
        ('Your code is {codigo}. It is valid for {minutos} minutes.\nIf you are not creating an Argos account, ignore this email.',
         'Seu código é {codigo}. Vale por {minutos} minutos.\nSe você não está criando uma conta no Argos, ignore este e-mail.'),
    'Ese código ya se usó':
        ('That code has already been used',
         'Esse código já foi usado'),
    'Pasó demasiado tiempo. Empezá de nuevo.':
        ('Too much time has passed. Start again.',
         'Passou tempo demais. Comece de novo.'),
    'No se pueden crear cuentas por ahora':
        ('Accounts cannot be created right now',
         'Não é possível criar contas no momento'),
    'Depende de la edición de Windows, que no se conoce':
        ('It depends on the Windows edition, which is unknown',
         'Depende da edição do Windows, que não é conhecida'),
    'Con soporte hasta el {fecha}':
        ('Supported until {fecha}',
         'Com suporte até {fecha}'),
    ' (salvo actualizaciones extendidas ESU)':
        (' (unless extended ESU updates)',
         ' (salvo atualizações estendidas ESU)'),
    ' (sin contar Ubuntu Pro)':
        (' (not counting Ubuntu Pro)',
         ' (sem contar o Ubuntu Pro)'),
    'Sin soporte desde el {fecha}':
        ('Unsupported since {fecha}',
         'Sem suporte desde {fecha}'),
    ' (salvo actualizaciones pagas ESU)':
        (' (unless paid ESU updates)',
         ' (salvo atualizações pagas ESU)'),
    'Página':
        ('Page',
         'Página'),
    'Total':
        ('Total',
         'Total'),
    'Hay fuentes sin actualizar o sin datos. Este reporte puede estar incompleto.':
        ('Some sources are out of date or empty. This report may be incomplete.',
         'Há fontes desatualizadas ou sem dados. Este relatório pode estar incompleto.'),
    'Equipos con un sistema operativo sin soporte: {n}.':
        ('Computers with an unsupported operating system: {n}.',
         'Computadores com um sistema operacional sem suporte: {n}.'),
    'Qué hacer primero':
        ('What to do first',
         'O que fazer primeiro'),
    'Actualizar {nombre}':
        ('Update {nombre}',
         'Atualizar {nombre}'),
    "No hay programas con fallas conocidas para actualizar. Eso no incluye lo que figura como 'no lo sé'.":
        ("There are no programs with known flaws to update. That does not cover what is listed as 'I don't know'.",
         "Não há programas com falhas conhecidas para atualizar. Isso não inclui o que aparece como 'não sei'."),
    'Qué podría pasar si no se actualiza':
        ('What could happen without updating',
         'O que poderia acontecer sem atualizar'),
    'Hay 1 falla que ya se usó en ataques reales, según CISA KEV.':
        ('There is 1 flaw already used in real attacks, according to CISA KEV.',
         'Há 1 falha já usada em ataques reais, segundo o CISA KEV.'),
    'Hay {n} fallas que ya se usaron en ataques reales, según CISA KEV.':
        ('There are {n} flaws already used in real attacks, according to CISA KEV.',
         'Há {n} falhas já usadas em ataques reais, segundo o CISA KEV.'),
    'Ninguna de las fallas encontradas figura como usada en ataques en CISA KEV.':
        ('None of the flaws found is listed in CISA KEV as used in attacks.',
         'Nenhuma das falhas encontradas aparece no CISA KEV como usada em ataques.'),
    'Según el tipo de falla:':
        ('Based on the type of flaw:',
         'Conforme o tipo de falha:'),
    'CISA informa que {n} de esas fallas se usaron en ataques de ransomware (equipos afectados: {equipos}): los archivos podrían quedar cifrados y podrían pedir un rescate.':
        ('CISA reports that {n} of those flaws were used in ransomware attacks (computers affected: {equipos}): files could be encrypted and a ransom could be demanded.',
         'A CISA informa que {n} dessas falhas foram usadas em ataques de ransomware (computadores afetados: {equipos}): os arquivos poderiam ser criptografados e poderiam pedir um resgate.'),
    'De {sin} de {n} fallas no hay información sobre el tipo.':
        ('There is no type information for {sin} of {n} flaws.',
         'Não há informação sobre o tipo de {sin} de {n} falhas.'),
    "No se encontraron fallas conocidas en lo que se pudo evaluar. Sobre lo que figura como 'no lo sé' no se puede decir nada.":
        ("No known flaws were found in what could be evaluated. Nothing can be said about what is listed as 'I don't know'.",
         "Não foram encontradas falhas conhecidas no que pôde ser avaliado. Nada se pode dizer sobre o que aparece como 'não sei'."),
    'Fallas, de la más urgente a la menos':
        ('Flaws, most urgent first',
         'Falhas, da mais urgente à menos urgente'),
    'Primero las usadas en ataques (CISA KEV); después por probabilidad de ataque (EPSS) y por gravedad (CVSS, de 0 a 10). Se listan {listadas} de {total}: las {kev} usadas en ataques y las siguientes más probables.':
        ('First those used in attacks (CISA KEV); then by likelihood of attack (EPSS) and severity (CVSS, 0 to 10). Showing {listadas} of {total}: the {kev} used in attacks and the next most likely.',
         'Primeiro as usadas em ataques (CISA KEV); depois por probabilidade de ataque (EPSS) e por gravidade (CVSS, de 0 a 10). Listadas {listadas} de {total}: as {kev} usadas em ataques e as seguintes mais prováveis.'),
    'Falla':
        ('Flaw',
         'Falha'),
    'Programa':
        ('Program',
         'Programa'),
    'En ataques':
        ('In attacks',
         'Em ataques'),
    'Gravedad':
        ('Severity',
         'Gravidade'),
    'Equipos':
        ('Computers',
         'Computadores'),
    'Qué podría pasar':
        ('What could happen',
         'O que poderia acontecer'),
    'Sí':
        ('Yes',
         'Sim'),
    'No figura':
        ('Not listed',
         'Não consta'),
    'Equipo por equipo':
        ('Computer by computer',
         'Computador por computador'),
    'sistema sin dato':
        ('unknown system',
         'sistema sem dado'),
    'Inventario':
        ('Inventory',
         'Inventário'),
    'Parches del sistema':
        ('System patches',
         'Correções do sistema'),
    '{n} fallas ({con} con actualización disponible, {kev} usadas en ataques)':
        ('{n} flaws ({con} with an update available, {kev} used in attacks)',
         '{n} falhas ({con} com atualização disponível, {kev} usadas em ataques)'),
    '{n} solo con Ubuntu Pro':
        ('{n} only with Ubuntu Pro',
         '{n} só com o Ubuntu Pro'),
    'Falta reiniciar: hay un kernel corregido instalado.':
        ('Restart needed: a fixed kernel is installed.',
         'Falta reiniciar: há um kernel corrigido instalado.'),
    'Instalada':
        ('Installed',
         'Instalada'),
    'Actualizar a':
        ('Update to',
         'Atualizar para'),
    'Fallas':
        ('Flaws',
         'Falhas'),
    'En KEV':
        ('In KEV',
         'No KEV'),
    'Estado':
        ('Status',
         'Estado'),
    'Ningún equipo se pudo evaluar.':
        ('No computer could be evaluated.',
         'Nenhum computador pôde ser avaliado.'),
    'Lo que no sabemos':
        ("What we don't know",
         'O que não sabemos'),
    'De estos equipos no se sabe si están en riesgo ({n}):':
        ('It is unknown whether these computers are at risk ({n}):',
         'Não se sabe se estes computadores estão em risco ({n}):'),
    'Equipo':
        ('Computer',
         'Computador'),
    'Grupo':
        ('Group',
         'Grupo'),
    'Por qué':
        ('Why',
         'Por quê'),
    'faltan datos':
        ('data is missing',
         'faltam dados'),
    "Ningún equipo quedó entero como 'no lo sé'.":
        ("No computer is entirely 'I don't know'.",
         "Nenhum computador ficou inteiro como 'não sei'."),
    'Además, equipos de los otros estados con algún programa sin evaluar: {n}.':
        ('Also, computers in other states with at least one program not evaluated: {n}.',
         'Além disso, computadores em outros estados com algum programa sem avaliar: {n}.'),
    'Fecha y cobertura de los datos':
        ('Data date and coverage',
         'Data e cobertura dos dados'),
    'Fuente':
        ('Source',
         'Fonte'),
    'Última actualización':
        ('Last update',
         'Última atualização'),
    'Cubre fallas desde':
        ('Covers flaws since',
         'Cobre falhas desde'),
    'nunca':
        ('never',
         'nunca'),
    'Al día':
        ('Up to date',
         'Em dia'),
    'Atrasada':
        ('Out of date',
         'Atrasada'),
    'No hay datos de ninguna fuente.':
        ('There is no data from any source.',
         'Não há dados de nenhuma fonte.'),
    'Un atacante podría ejecutar código en la PC o tomar control del programa.':
        ('An attacker could run code on the computer or take control of the program.',
         'Um invasor poderia executar código no computador ou tomar o controle do programa.'),
    'Un atacante podría leer información que no debería ver, como datos en memoria o archivos.':
        ('An attacker could read information they should not see, such as data in memory or files.',
         'Um invasor poderia ler informações que não deveria ver, como dados na memória ou arquivos.'),
    'El programa podría dejar de funcionar o trabar la PC.':
        ('The program could stop working or freeze the computer.',
         'O programa poderia parar de funcionar ou travar o computador.'),
    'Un atacante podría saltear restricciones de seguridad o permisos.':
        ('An attacker could bypass security restrictions or permissions.',
         'Um invasor poderia contornar restrições de segurança ou permissões.'),
    'Una página o un archivo podrían engañar a quien usa la PC mostrando algo distinto de lo real.':
        ('A page or file could deceive the person using the computer by showing something other than what is real.',
         'Uma página ou um arquivo poderiam enganar quem usa o computador, mostrando algo diferente do real.'),
    'Un atacante podría leer o escribir archivos fuera de la carpeta prevista.':
        ('An attacker could read or write files outside the intended folder.',
         'Um invasor poderia ler ou gravar arquivos fora da pasta prevista.'),
    'Un atacante podría insertar instrucciones en páginas web y actuar en nombre del usuario.':
        ('An attacker could inject instructions into web pages and act as the user.',
         'Um invasor poderia inserir instruções em páginas web e agir em nome do usuário.'),
    'Datos preparados por un atacante podrían hacer que el programa se comporte de forma no prevista.':
        ('Data crafted by an attacker could make the program behave unexpectedly.',
         'Dados preparados por um invasor poderiam fazer o programa se comportar de forma imprevista.'),
    '1 equipo sin poder confirmar':
        ('1 computer could not be confirmed',
         '1 computador sem confirmação'),
    'Avisos de Mozilla':
        ('Mozilla advisories',
         'Avisos da Mozilla'),
    'CISA informa que 1 de esas fallas se usó en ataques de ransomware (equipos afectados: {equipos}): los archivos podrían quedar cifrados y podrían pedir un rescate.':
        ('CISA reports that 1 of those flaws was used in ransomware attacks (computers affected: {equipos}): files could be encrypted and a ransom could be demanded.',
         'A CISA informa que 1 dessas falhas foi usada em ataques de ransomware (computadores afetados: {equipos}): os arquivos poderiam ser criptografados e poderiam pedir um resgate.'),
}
