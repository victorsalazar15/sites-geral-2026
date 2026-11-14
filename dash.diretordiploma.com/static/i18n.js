// /static/i18n.js — atualizado p/ documentos dinâmicos (docs.CC.tipo.*)
(function () {
  // ---- Config ----
  const LS_KEY = "locale";           // persistência do idioma
  const DEFAULT_LOCALE = "en-US";    // padrão se nada detectado

  // País -> locale (pode expandir à vontade)
  const COUNTRY_TO_LOCALE = {
    BR: "pt-BR",
    PT: "pt-PT",
    ES: "es-ES",
    PE: "es-PE",
    EC: "es-EC",
    CO: "es-CO",
    US: "en-US",
    DO: "es-DO",
    IT: "en-US", // (sem variante PT/ES específica; você pode trocar)
    // América Latina (exemplos para expandir rápido):
    AR: "es-AR",
    CL: "es-CL",
    MX: "es-MX",
    UY: "es-UY",
    PY: "es-PY",
    BO: "es-BO",
    VE: "es-VE",
    CR: "es-CR",
    PA: "es-PA",
    NI: "es-NI",
    HN: "es-HN",
    SV: "es-SV",
    GT: "es-GT",
    PR: "es-PR"
  };

  // ---- Função geradora para espanhol (variante por país no label do select) ----
  function baseEs(countryName) {
    return {
      meta: { title: "Registro — Servicio Local" },
      brand: { name: "Servicio", tagline: "local", legal: "Servicio Local. Todos los derechos reservados." },
      nav: { signup: "Registro", privacy: "Privacidad", help: "Ayuda" },
      hero: { title: "Crea tu cuenta", subtitle: "Formulario por etapas con valores locales y validaciones del país." },
      progress: { label: "Progreso del registro" },
      steps: {
        0: { title: "Paso 0 — País, correo y teléfono" },
        1: { title: "Paso 1 — Identificación" },
        2: { title: "Paso 2 — Curso y familia" },
        3: { title: "Paso 3 — Fechas escolares" },
        4: { title: "Paso 4 — Subidas y confirmación" },
        5: { title: "Dirección" }
      },
      form: {
        country: { label: "País", placeholder: "Selecciona", hint: "Preseleccionado por IP (puedes cambiar)." },
        email: { label: "Correo electrónico", placeholder: "tu@email.com" },
        phone: { label: "Teléfono (WhatsApp)", placeholder: "Ingresa tu número", hint: "Elige la bandera/código o escribe — el formato es automático." },
        countryName: { label: "Nombre del país (opcional)", placeholder: "Escribe el país" },
        fullName: { label: "Nombre completo", placeholder: "Tu nombre completo" },
        birthDate: { label: "Fecha de nacimiento" },
        birthCity: { label: "Ciudad de nacimiento", placeholder: "Ciudad" },
        document: { label: "Documento", placeholder: "Según tu país", hint: "Validamos el formato de documentos locales." },
        documentType: { label: "Tipo de documento", placeholder: "Selecciona un tipo" },
        issuer: { label: "Entidad emisora", placeholder: "Ej.: RENIEC, DGCI..." },
        fatherName: { label: "Nombre del padre", placeholder: "Nombre" },
        motherName: { label: "Nombre de la madre", placeholder: "Nombre" },
        courseName: { label: "Nombre del curso", placeholder: "Curso" },
        higherEndDate: { label: "Fecha final de educación superior" },
        higherEndCity: { label: "Ciudad de finalización", placeholder: "Ciudad" },
        secondaryInstitute: { label: "Instituto de educación secundaria", placeholder: "Escuela" },
        secondaryEndDate: { label: "Fecha final de secundaria" },
        photoId: { label: "Foto 3×4" },
        signaturePhoto: { label: "Foto de la firma" },
        docFront: { label: "Documento (frente)" },
        docBack: { label: "Documento (reverso)" },
        consent: { label: "Estoy de acuerdo con la política de uso de datos." },
        addr1: { label: "Dirección (línea 1)", placeholder: "Calle, número" },
        addrNumber: {
          label: "Número",
          placeholder: "Ej.: 123, 123A, S/N",
          hint: "Indica el número del inmueble (admite letras y “S/N”)."
        },
        addr2: { label: "Complemento", placeholder: "Apto, bloque (opcional)" },
        postal: { label: "Código postal", placeholder: "Código" },
        city: { label: "Ciudad", placeholder: "Ciudad" },
        stateRegion: { label: "Estado/Provincia/Región", placeholder: "Estado/Provincia/Región" },
        provinceCode: { label: "Código administrativo (opcional)", placeholder: "Código" },
        secondaryEndYear: { label: "Año de finalización de secundaria", hint: "Solo el año (AAAA)." },
      },
      actions: { next: "Siguiente", back: "Volver", confirmAndSend: "Confirmar y enviar", saveAddress: "Guardar dirección", toggleTheme: "Cambiar tema" },
      countries: {
        BR: "Brasil", PT: "Portugal", ES: "España", PE: "Perú", EC: "Ecuador", CO: "Colombia",
        US: "Estados Unidos", DO: "República Dominicana", XX: countryName
      },

      // ---- Mensajes (toasts/errores/éxitos) ----
      msg: {
        step0: {
          fillCountryEmail: "Completa país y correo.",
          fillPhone: "Indica tu teléfono."
        },
        phone: { invalid: "Teléfono inválido. Revisa bandera/código y número." },
        draft: { saveFail: "Error al guardar el borrador.", saved: "Borrador guardado." },
        step: {
          idMissing: "Falta ID. Vuelve al paso 0.",
          saveFail: "Error al guardar el paso {n}.",
          saved: "Paso {n} guardado."
        },
        doc: {
          invalidForCountry: "Documento inválido para el país seleccionado.",
          missing: "Documento obligatorio."
        },
        upload: {
          fileTooBig: "El archivo {name} supera 8MB.",
          mimeNotAllowed: "Tipo no permitido ({type}).",
          fail: "Error al subir {kind}."
        },
        confirm: {
          idMissing: "Falta ID. Vuelve al paso 0.",
          fail: "Error al confirmar.",
          okLabel: "Formulario confirmado. Continúa con la dirección.",
          okToast: "Confirmación realizada. Indica la dirección."
        },
        addrNumber: {
          required: "Indica el número del inmueble (o S/N)."
        },
        address: {
          fillRequired: "Completa todos los campos obligatorios de dirección.",
          fail: "Error al guardar la dirección.",
          okInline: "Dirección guardada con éxito.",
          done: "Registro completo. ¡Gracias!",
          autofilled: "Dirección completada automáticamente."
        },
        boot: {
          resume: "Borrador encontrado. Continúa donde lo dejaste.",
          welcome: "¡Bienvenido! Completa país, correo y teléfono para comenzar."
        },
        ipbadge: "{country} · IP {ip}"
      },
      // ---- Labels/Hints de documentos por país (UI + tipos específicos) ----
      docs: {
        defaultLabel: "Documento",
        defaultPlaceholder: "Completa el documento",
        defaultHint: "Completa según tu país.",
        // Brasil
        BR: {
          label: "CPF o RG",
          hint: "CPF con 11 dígitos.",
          cpf: {
            label: "CPF",
            placeholder: "000.000.000-00",
            hint: "11 dígitos (se formatea automáticamente)."
          },
          rg: {
            label: "RG",
            placeholder: "00.000.000-X",
            hint: "Puede incluir dígito verificador."
          }
        },
        // Portugal
        PT: {
          label: "NIF (PT)",
          hint: "NIF con 9 dígitos.",
          nif: {
            label: "NIF",
            placeholder: "123456789",
            hint: "9 dígitos."
          },
          cc: {
            label: "Cartão de Cidadão",
            placeholder: "AB1234567",
            hint: "8–12 caracteres alfanuméricos."
          }
        },
        // España
        ES: {
          label: "DNI / NIE",
          hint: "DNI: 8 dígitos + letra; NIE: X/Y/Z + 7 dígitos + letra.",
          dni: {
            label: "DNI",
            placeholder: "00000000A",
            hint: "8 dígitos + letra."
          },
          nie: {
            label: "NIE",
            placeholder: "X0000000A",
            hint: "X/Y/Z + 7 dígitos + letra."
          }
        },
        // Perú
        PE: {
          label: "DNI (PE)",
          hint: "DNI con 8 dígitos.",
          dni: {
            label: "DNI",
            placeholder: "12345678",
            hint: "8 dígitos."
          }
        },
        // Ecuador
        EC: {
          label: "Cédula (EC)",
          hint: "Cédula con 10 dígitos.",
          cedula: {
            label: "Cédula",
            placeholder: "0123456789",
            hint: "10 dígitos."
          }
        },
        // Colombia
        CO: {
          label: "Cédula (CO)",
          hint: "6 a 10 dígitos.",
          cedula: {
            label: "Cédula",
            placeholder: "1234567890",
            hint: "6–10 dígitos."
          }
        },
        // Estados Unidos
        US: {
          label: "Documento (US)",
          hint: "SSN u otro.",
          ssn: {
            label: "SSN",
            placeholder: "000-00-0000",
            hint: "9 dígitos (se formatea como XXX-XX-XXXX)."
          },
          dl: {
            label: "Driver License",
            placeholder: "ID",
            hint: "5–16 caracteres alfanuméricos (varía por estado)."
          }
        },
        // Italia
        IT: {
          label: "Codice Fiscale",
          hint: "16 caracteres alfanuméricos.",
          cf: {
            label: "Codice Fiscale",
            placeholder: "RSSMRA85T10A562S",
            hint: "16 caracteres alfanuméricos."
          }
        },
        // Rep. Dominicana
        DO: {
          label: "Cédula (DO)",
          hint: "11 dígitos (XXX-XXXXXXX-X).",
          cedula: {
            label: "Cédula",
            placeholder: "000-0000000-0",
            hint: "Se acepta con o sin guiones."
          }
        }
      },
      // ---- Tipos de documento a persistir no backend (genérico) ----
      docType: {
        default: "DOC",
        BR: "CPF/RG",
        PT: "NIF",
        ES: "DNI/NIE",
        PE: "DNI",
        EC: "CEDULA",
        CO: "CEDULA",
        US: "SSN/DL",
        IT: "CF",
        DO: "CEDULA"
      }
    };
  }

  // ---- Dicionário de textos ----
  const DICT = {
    // -------------------- EN-US --------------------
    "en-US": {
      meta: { title: "Registration — Local Service" },
      brand: { name: "Local", tagline: "service", legal: "Local Service. All rights reserved." },
      nav: { signup: "Sign up", privacy: "Privacy", help: "Help" },
      hero: {
        title: "Create your account",
        subtitle: "Step-by-step form with country smart defaults and local validations."
      },
      progress: { label: "Registration progress" },
      steps: {
        0: { title: "Step 0 — Country, email and phone" },
        1: { title: "Step 1 — Identification" },
        2: { title: "Step 2 — Course and family" },
        3: { title: "Step 3 — School dates" },
        4: { title: "Step 4 — Uploads and confirmation" },
        5: { title: "Address" }
      },
      form: {
        country: { label: "Country", placeholder: "Select", hint: "Preselected by IP (you can change)." },
        email: { label: "Email", placeholder: "your@email.com" },
        phone: { label: "Phone (WhatsApp)", placeholder: "Enter your number", hint: "Pick the flag/area code or type your number — formatting is automatic." },
        countryName: { label: "Country name (optional)", placeholder: "Type the country name" },
        fullName: { label: "Full name", placeholder: "Your full name" },
        birthDate: { label: "Date of birth" },
        birthCity: { label: "City of birth", placeholder: "City" },
        document: { label: "Document", placeholder: "Fill according to your country", hint: "We validate the format for local documents." },
        documentType: { label: "Document type", placeholder: "Select a type" },
        issuer: { label: "Issuing authority", placeholder: "e.g. SSP, DGCI..." },
        fatherName: { label: "Father’s name", placeholder: "Name" },
        motherName: { label: "Mother’s name", placeholder: "Name" },
        courseName: { label: "Course name", placeholder: "Course" },
        higherEndDate: { label: "Higher education end date" },
        higherEndCity: { label: "City of completion", placeholder: "City" },
        secondaryInstitute: { label: "Secondary education institute", placeholder: "School" },
        secondaryEndDate: { label: "Secondary end date" },
        photoId: { label: "Photo ID (3×4)" },
        signaturePhoto: { label: "Signature photo" },
        docFront: { label: "Document front" },
        docBack: { label: "Document back" },
        consent: { label: "I agree with the policy on data usage." },
        addr1: { label: "Address (line 1)", placeholder: "Street, number" },
        addrNumber: {
          label: "Number",
          placeholder: "e.g.: 123, 123A, N/A",
          hint: "Enter the building number (letters and 'N/A' accepted)."
        },
        addr2: { label: "Address 2", placeholder: "Apt, block (optional)" },
        postal: { label: "Postal code", placeholder: "ZIP / Postal" },
        city: { label: "City", placeholder: "City" },
        stateRegion: { label: "State/Province/Region", placeholder: "State/Province/Region" },
        provinceCode: { label: "Administrative code (optional)", placeholder: "Code" },
        secondaryEndYear: { label: "High school end year", hint: "Year only (YYYY)." },
      },
      actions: {
        next: "Next",
        back: "Back",
        confirmAndSend: "Confirm and send",
        saveAddress: "Save address",
        toggleTheme: "Toggle color theme"
      },
      countries: {
        BR: "Brazil", PT: "Portugal", ES: "Spain", PE: "Peru", EC: "Ecuador", CO: "Colombia",
        US: "United States", DO: "Dominican Republic"
      },
      msg: {
        step0: {
          fillCountryEmail: "Fill country and email.",
          fillPhone: "Enter your phone number."
        },
        phone: { invalid: "Invalid phone. Check the flag/area code and number." },
        draft: { saveFail: "Failed to save draft.", saved: "Draft saved." },
        step: {
          idMissing: "Missing ID. Go back to step 0.",
          saveFail: "Failed to save step {n}.",
          saved: "Step {n} saved."
        },
        doc: {
          invalidForCountry: "Invalid document for the selected country.",
          missing: "Document is required."
        },
        upload: {
          fileTooBig: "File {name} exceeds 8MB.",
          mimeNotAllowed: "Type not allowed ({type}).",
          fail: "Upload failed: {kind}."
        },
        confirm: {
          idMissing: "Missing ID. Go back to step 0.",
          fail: "Failed to confirm.",
          okLabel: "Form confirmed. Proceed to address.",
          okToast: "Confirmation done. Provide your address."
        },
        addrNumber: {
          required: "Enter the building number (or N/A)."
        },
        address: {
          fillRequired: "Fill in all required address fields.",
          fail: "Failed to save address.",
          okInline: "Address saved successfully.",
          done: "Registration complete. Thank you!",
          autofilled: "Address auto-filled."
        },
        boot: {
          resume: "Draft found. Continue where you left off.",
          welcome: "Welcome! Fill country, email and phone to get started."
        },
        ipbadge: "{country} · IP {ip}"
      },
      // ---- Labels/Hints de documentos por país + tipos ----
      docs: {
        defaultLabel: "Document",
        defaultPlaceholder: "Enter your document",
        defaultHint: "Fill according to your country.",
        BR: {
          label: "CPF or RG",
          hint: "CPF has 11 digits, numbers only.",
          cpf: { label: "CPF", placeholder: "000.000.000-00", hint: "11 digits (auto formatted)." },
          rg:  { label: "RG",  placeholder: "00.000.000-X",  hint: "May include check digit." }
        },
        PT: {
          label: "NIF (PT)",
          hint: "NIF has 9 digits.",
          nif: { label: "NIF", placeholder: "123456789", hint: "9 digits." },
          cc:  { label: "Citizen Card", placeholder: "AB1234567", hint: "8–12 alphanumeric chars." }
        },
        ES: {
          label: "DNI / NIE",
          hint: "DNI: 8 digits + letter; NIE: X/Y/Z + 7 digits + letter.",
          dni: { label: "DNI", placeholder: "00000000A", hint: "8 digits + letter." },
          nie: { label: "NIE", placeholder: "X0000000A", hint: "X/Y/Z + 7 digits + letter." }
        },
        PE: {
          label: "DNI (PE)",
          hint: "DNI has 8 digits.",
          dni: { label: "DNI", placeholder: "12345678", hint: "8 digits." }
        },
        EC: {
          label: "Cédula (EC)",
          hint: "Cédula has 10 digits.",
          cedula: { label: "Cédula", placeholder: "0123456789", hint: "10 digits." }
        },
        CO: {
          label: "Cédula (CO)",
          hint: "6 to 10 digits.",
          cedula: { label: "Cédula", placeholder: "1234567890", hint: "6–10 digits." }
        },
        US: {
          label: "Document (US)",
          hint: "SSN or Driver License.",
          ssn: { label: "SSN", placeholder: "000-00-0000", hint: "9 digits (auto formatted)." },
          dl:  { label: "Driver License", placeholder: "ID", hint: "Varies by state (5–16 alphanumeric)." }
        },
        IT: {
          label: "Codice Fiscale",
          hint: "16 alphanumeric characters.",
          cf:  { label: "Codice Fiscale", placeholder: "RSSMRA85T10A562S", hint: "16 alphanumeric." }
        },
        DO: {
          label: "Cédula (DO)",
          hint: "11 digits (XXX-XXXXXXX-X).",
          cedula: { label: "Cédula", placeholder: "000-0000000-0", hint: "Hyphens optional." }
        }
      },
      docType: {
        default: "DOC",
        BR: "CPF/RG",
        PT: "NIF",
        ES: "DNI/NIE",
        PE: "DNI",
        EC: "CEDULA",
        CO: "CEDULA",
        US: "SSN/DL",
        IT: "CF",
        DO: "CEDULA"
      }
    },

    // -------------------- PT-BR --------------------
    "pt-BR": {
      meta: { title: "Cadastro — Serviço Local" },
      brand: { name: "Serviço", tagline: "local", legal: "Serviço Local. Todos os direitos reservados." },
      nav: { signup: "Cadastro", privacy: "Privacidade", help: "Ajuda" },
      hero: { title: "Crie sua conta", subtitle: "Formulário por etapas com padrões do país e validações locais." },
      progress: { label: "Progresso do cadastro" },
      steps: {
        0: { title: "Etapa 0 — País, e-mail e telefone" },
        1: { title: "Etapa 1 — Identificação" },
        2: { title: "Etapa 2 — Curso e família" },
        3: { title: "Etapa 3 — Datas escolares" },
        4: { title: "Etapa 4 — Uploads e confirmação" },
        5: { title: "Endereço" }
      },
      form: {
        country: { label: "País", placeholder: "Selecione", hint: "Pré-selecionado por IP (você pode alterar)." },
        email: { label: "E-mail", placeholder: "seu@email.com" },
        phone: { label: "Telefone (WhatsApp)", placeholder: "Digite seu número", hint: "Escolha a bandeira/DDD ou digite — a formatação é automática." },
        countryName: { label: "Nome do país (opcional)", placeholder: "Digite o nome do país" },
        fullName: { label: "Nome completo", placeholder: "Seu nome completo" },
        birthDate: { label: "Data de nascimento" },
        birthCity: { label: "Cidade de nascimento", placeholder: "Cidade" },
        document: { label: "Documento", placeholder: "Conforme seu país", hint: "Validamos o formato de documentos locais." },
        documentType: { label: "Tipo de documento", placeholder: "Selecione um tipo" },
        issuer: { label: "Órgão emissor", placeholder: "Ex.: SSP, DGCI..." },
        fatherName: { label: "Nome do pai", placeholder: "Nome" },
        motherName: { label: "Nome da mãe", placeholder: "Nome" },
        courseName: { label: "Nome do curso", placeholder: "Curso" },
        higherEndDate: { label: "Data fim curso superior" },
        higherEndCity: { label: "Cidade fim do curso", placeholder: "Cidade" },
        secondaryInstitute: { label: "Instituto de educação secundária", placeholder: "Escola" },
        secondaryEndDate: { label: "Data fim da secundária" },
        photoId: { label: "Foto 3×4 (FOTO_CARNET)" },
        signaturePhoto: { label: "Foto da assinatura (ASSINATURA)" },
        docFront: { label: "Documento frente (DOC_FRENTE)" },
        docBack: { label: "Documento verso (DOC_VERSO)" },
        consent: { label: "Concordo com o uso dos dados conforme a política." },
        addr1: { label: "Endereço (linha 1)", placeholder: "Rua, número" },
        addrNumber: {
          label: "Número",
          placeholder: "Ex.: 123, 123A, S/N",
          hint: "Informe o número do imóvel (aceita letras e “S/N”)."
        },
        addr2: { label: "Complemento", placeholder: "Apto, bloco (opcional)" },
        postal: { label: "Código postal", placeholder: "CEP / Código" },
        city: { label: "Cidade", placeholder: "Cidade" },
        stateRegion: { label: "Estado/Província/Região", placeholder: "Estado/Província/Região" },
        provinceCode: { label: "Código administrativo (opcional)", placeholder: "Código" },
        secondaryEndYear: { label: "Ano de conclusão do Ensino Médio", hint: "Apenas o ano (AAAA)." },
      },
      actions: { next: "Seguir", back: "Voltar", confirmAndSend: "Confirmar e enviar", saveAddress: "Salvar endereço", toggleTheme: "Alternar tema" },
      countries: { BR: "Brasil", PT: "Portugal", ES: "Espanha", PE: "Peru", EC: "Equador", CO: "Colômbia", US: "Estados Unidos", DO: "República Dominicana" },
      msg: {
        step0: {
          fillCountryEmail: "Preencha país e e-mail.",
          fillPhone: "Informe o telefone."
        },
        phone: { invalid: "Telefone inválido. Verifique a bandeira/DDD e o número." },
        draft: { saveFail: "Falha ao salvar rascunho.", saved: "Rascunho salvo." },
        step: {
          idMissing: "ID ausente. Volte ao passo 0.",
          saveFail: "Falha ao salvar etapa {n}.",
          saved: "Etapa {n} salva."
        },
        doc: {
          invalidForCountry: "Documento inválido para o país selecionado.",
          missing: "Documento obrigatório."
        },
        upload: {
          fileTooBig: "Arquivo {name} excede 8MB.",
          mimeNotAllowed: "Tipo não permitido ({type}).",
          fail: "Falha no upload {kind}."
        },
        confirm: {
          idMissing: "ID ausente. Volte ao passo 0.",
          fail: "Falha ao confirmar.",
          okLabel: "Formulário confirmado. Avance para endereço.",
          okToast: "Confirmação realizada. Informe o endereço."
        },
        addrNumber: {
          required: "Informe o número do imóvel (ou S/N)."
        },
        address: {
          fillRequired: "Preencha todos os campos obrigatórios de endereço.",
          fail: "Falha ao salvar endereço.",
          okInline: "Endereço salvo com sucesso.",
          done: "Cadastro completo. Obrigado!",
          autofilled: "Endereço preenchido automaticamente."
        },
        boot: {
          resume: "Rascunho encontrado. Continue de onde parou.",
          welcome: "Bem-vindo! Preencha país, e-mail e telefone para começar."
        },
        ipbadge: "{country} · IP {ip}"
      },
      docs: {
        defaultLabel: "Documento",
        defaultPlaceholder: "Digite o documento",
        defaultHint: "Preencha conforme seu país.",
        BR: {
          label: "CPF ou RG",
          hint: "CPF com 11 dígitos, apenas números.",
          cpf: { label: "CPF", placeholder: "000.000.000-00", hint: "11 dígitos (formatação automática)." },
          rg:  { label: "RG",  placeholder: "00.000.000-X",  hint: "Pode conter dígito verificador." }
        },
        PT: {
          label: "NIF (PT)",
          hint: "NIF com 9 dígitos.",
          nif: { label: "NIF", placeholder: "123456789", hint: "9 dígitos." },
          cc:  { label: "Cartão de Cidadão", placeholder: "AB1234567", hint: "8–12 caracteres alfanuméricos." }
        },
        ES: {
          label: "DNI / NIE",
          hint: "DNI: 8 dígitos + letra; NIE: X/Y/Z + 7 dígitos + letra.",
          dni: { label: "DNI", placeholder: "00000000A", hint: "8 dígitos + letra." },
          nie: { label: "NIE", placeholder: "X0000000A", hint: "X/Y/Z + 7 dígitos + letra." }
        },
        PE: {
          label: "DNI (PE)",
          hint: "DNI com 8 dígitos.",
          dni: { label: "DNI", placeholder: "12345678", hint: "8 dígitos." }
        },
        EC: {
          label: "Cédula (EC)",
          hint: "Cédula com 10 dígitos.",
          cedula: { label: "Cédula", placeholder: "0123456789", hint: "10 dígitos." }
        },
        CO: {
          label: "Cédula (CO)",
          hint: "6 a 10 dígitos.",
          cedula: { label: "Cédula", placeholder: "1234567890", hint: "6–10 dígitos." }
        },
        US: {
          label: "Documento (US)",
          hint: "SSN ou Driver License.",
          ssn: { label: "SSN", placeholder: "000-00-0000", hint: "9 dígitos (formatação automática)." },
          dl:  { label: "Driver License", placeholder: "ID", hint: "Varia por estado (5–16 alfanum.)." }
        },
        IT: {
          label: "Codice Fiscale",
          hint: "16 caracteres alfanuméricos.",
          cf:  { label: "Codice Fiscale", placeholder: "RSSMRA85T10A562S", hint: "16 alfanuméricos." }
        },
        DO: {
          label: "Cédula (DO)",
          hint: "11 dígitos (XXX-XXXXXXX-X).",
          cedula: { label: "Cédula", placeholder: "000-0000000-0", hint: "Aceita com/sem hífens." }
        }
      },
      docType: {
        default: "DOC",
        BR: "CPF/RG",
        PT: "NIF",
        ES: "DNI/NIE",
        PE: "DNI",
        EC: "CEDULA",
        CO: "CEDULA",
        US: "SSN/DL",
        IT: "CF",
        DO: "CEDULA"
      }
    },

    // -------------------- PT-PT --------------------
    "pt-PT": {
      meta: { title: "Registo — Serviço Local" },
      brand: { name: "Serviço", tagline: "local", legal: "Serviço Local. Todos os direitos reservados." },
      nav: { signup: "Registo", privacy: "Privacidade", help: "Ajuda" },
      hero: { title: "Crie a sua conta", subtitle: "Formulário por etapas com padrões do país e validações locais." },
      progress: { label: "Progresso do registo" },
      steps: {
        0:{title:"Etapa 0 — País, e-mail e telefone"},
        1:{title:"Etapa 1 — Identificação"},
        2:{title:"Etapa 2 — Curso e família"},
        3:{title:"Etapa 3 — Datas escolares"},
        4:{title:"Etapa 4 — Uploads e confirmação"},
        5:{title:"Morada"}
      },
      form: {
        country:{label:"País",placeholder:"Selecione",hint:"Pré-selecionado por IP (pode alterar)."},
        email:{label:"E-mail",placeholder:"o.seu@email.com"},
        phone:{label:"Telefone (WhatsApp)",placeholder:"Introduza o seu número",hint:"Escolha a bandeira/indicativo ou escreva — a formatação é automática."},
        countryName:{label:"Nome do país (opcional)",placeholder:"Introduza o país"},
        fullName:{label:"Nome completo",placeholder:"O seu nome completo"},
        birthDate:{label:"Data de nascimento"},
        birthCity:{label:"Cidade de nascimento",placeholder:"Cidade"},
        document:{label:"Documento",placeholder:"De acordo com o país",hint:"Validamos o formato de documentos locais."},
        documentType:{label:"Tipo de documento",placeholder:"Selecione um tipo"},
        issuer:{label:"Entidade emissora",placeholder:"Ex.: SSP, DGCI..."},
        fatherName:{label:"Nome do pai",placeholder:"Nome"},
        motherName:{label:"Nome da mãe",placeholder:"Nome"},
        courseName:{label:"Nome do curso",placeholder:"Curso"},
        higherEndDate:{label:"Data fim ensino superior"},
        higherEndCity:{label:"Cidade de conclusão",placeholder:"Cidade"},
        secondaryInstitute:{label:"Instituto do ensino secundário",placeholder:"Escola"},
        secondaryEndDate:{label:"Data fim do secundário"},
        photoId:{label:"Foto 3×4"},
        signaturePhoto:{label:"Foto da assinatura"},
        docFront:{label:"Documento (frente)"},
        docBack:{label:"Documento (verso)"},
        consent:{label:"Concordo com a política de utilização de dados."},
        addr1:{label:"Morada (linha 1)",placeholder:"Rua, número"},
        addrNumber:{
          label:"Número",
          placeholder:"Ex.: 123, 123A, S/N",
          hint:"Indique o número do imóvel (admite letras e “S/N”)."
        },
        addr2:{label:"Complemento",placeholder:"Apto, bloco (opcional)"},
        postal:{label:"Código postal",placeholder:"Código"},
        city:{label:"Cidade",placeholder:"Cidade"},
        stateRegion:{label:"Distrito/Região",placeholder:"Distrito/Região"},
        provinceCode:{label:"Código administrativo (opcional)",placeholder:"Código"},
        secondaryEndYear: { label: "Ano de conclusão do secundário", hint: "Apenas o ano (AAAA)." },
      },
      actions:{next:"Seguinte",back:"Voltar",confirmAndSend:"Confirmar e enviar",saveAddress:"Guardar morada",toggleTheme:"Alternar tema"},
      countries:{BR:"Brasil",PT:"Portugal",ES:"Espanha",PE:"Peru",EC:"Equador",CO:"Colômbia",US:"Estados Unidos",DO:"República Dominicana"},
      msg: {
        step0: {
          fillCountryEmail: "Preencha país e e-mail.",
          fillPhone: "Indique o telefone."
        },
        phone: { invalid: "Telefone inválido. Verifique a bandeira/indicativo e o número." },
        draft: { saveFail: "Falha ao guardar rascunho.", saved: "Rascunho guardado." },
        step: {
          idMissing: "ID ausente. Volte ao passo 0.",
          saveFail: "Falha ao guardar a etapa {n}.",
          saved: "Etapa {n} guardada."
        },
        doc: {
          invalidForCountry: "Documento inválido para o país selecionado.",
          missing: "Documento obrigatório."
        },
        upload: {
          fileTooBig: "Ficheiro {name} excede 8MB.",
          mimeNotAllowed: "Tipo não permitido ({type}).",
          fail: "Falha no upload {kind}."
        },
        confirm: {
          idMissing: "ID ausente. Volte ao passo 0.",
          fail: "Falha ao confirmar.",
          okLabel: "Formulário confirmado. Avance para a morada.",
          okToast: "Confirmação realizada. Indique a morada."
        },
        addrNumber: {
          required: "Indique o número do imóvel (ou S/N)."
        },
        address: {
          fillRequired: "Preencha todos os campos obrigatórios da morada.",
          fail: "Falha ao guardar a morada.",
          okInline: "Morada guardada com sucesso.",
          done: "Registo completo. Obrigado!",
          autofilled: "Morada preenchida automaticamente."
        },
        boot: {
          resume: "Rascunho encontrado. Continue de onde parou.",
          welcome: "Bem-vindo! Preencha país, e-mail e telefone para começar."
        },
        ipbadge: "{country} · IP {ip}"
      },
      docs: {
        defaultLabel: "Documento",
        defaultPlaceholder: "Introduza o documento",
        defaultHint: "Preencha conforme o seu país.",
        BR: {
          label: "CPF ou RG",
          hint: "CPF com 11 dígitos.",
          cpf: { label: "CPF", placeholder: "000.000.000-00", hint: "11 dígitos (formatação automática)." },
          rg:  { label: "RG",  placeholder: "00.000.000-X",  hint: "Pode conter dígito verificador." }
        },
        PT: {
          label: "NIF (PT)",
          hint: "NIF com 9 dígitos.",
          nif: { label: "NIF", placeholder: "123456789", hint: "9 dígitos." },
          cc:  { label: "Cartão de Cidadão", placeholder: "AB1234567", hint: "8–12 alfanuméricos." }
        },
        ES: {
          label: "DNI / NIE",
          hint: "DNI: 8 dígitos + letra; NIE: X/Y/Z + 7 dígitos + letra.",
          dni: { label: "DNI", placeholder: "00000000A", hint: "8 dígitos + letra." },
          nie: { label: "NIE", placeholder: "X0000000A", hint: "X/Y/Z + 7 dígitos + letra." }
        },
        PE: {
          label: "DNI (PE)",
          hint: "DNI com 8 dígitos.",
          dni: { label: "DNI", placeholder: "12345678", hint: "8 dígitos." }
        },
        EC: {
          label: "Cédula (EC)",
          hint: "Cédula com 10 dígitos.",
          cedula: { label: "Cédula", placeholder: "0123456789", hint: "10 dígitos." }
        },
        CO: {
          label: "Cédula (CO)",
          hint: "6 a 10 dígitos.",
          cedula: { label: "Cédula", placeholder: "1234567890", hint: "6–10 dígitos." }
        },
        US: {
          label: "Documento (US)",
          hint: "SSN ou Driver License.",
          ssn: { label: "SSN", placeholder: "000-00-0000", hint: "9 dígitos (formatação automática)." },
          dl:  { label: "Driver License", placeholder: "ID", hint: "Varia por estado (5–16 alfanum.)." }
        },
        IT: {
          label: "Codice Fiscale",
          hint: "16 caracteres alfanuméricos.",
          cf:  { label: "Codice Fiscale", placeholder: "RSSMRA85T10A562S", hint: "16 alfanuméricos." }
        },
        DO: {
          label: "Cédula (DO)",
          hint: "11 dígitos (XXX-XXXXXXX-X).",
          cedula: { label: "Cédula", placeholder: "000-0000000-0", hint: "Aceita com/sem hífens." }
        }
      },
      docType: {
        default: "DOC",
        BR: "CPF/RG",
        PT: "NIF",
        ES: "DNI/NIE",
        PE: "DNI",
        EC: "CEDULA",
        CO: "CEDULA",
        US: "SSN/DL",
        IT: "CF",
        DO: "CEDULA"
      }
    },

    // -------------------- Espanhol (variantes) --------------------
    "es-ES": baseEs("España"),
    "es-PE": baseEs("Perú"),
    "es-EC": baseEs("Ecuador"),
    "es-CO": baseEs("Colombia"),
    "es-DO": baseEs("República Dominicana"),
    "es-MX": baseEs("México"),
    "es-AR": baseEs("Argentina"),
    "es-CL": baseEs("Chile"),
    "es-UY": baseEs("Uruguay"),
    "es-PY": baseEs("Paraguay"),
    "es-BO": baseEs("Bolivia"),
    "es-VE": baseEs("Venezuela"),
    "es-CR": baseEs("Costa Rica"),
    "es-PA": baseEs("Panamá"),
    "es-NI": baseEs("Nicaragua"),
    "es-HN": baseEs("Honduras"),
    "es-SV": baseEs("El Salvador"),
    "es-GT": baseEs("Guatemala"),
    "es-PR": baseEs("Puerto Rico")
  };

  // ---- Engine ----
  function getLocaleFromLS() {
    try { return localStorage.getItem(LS_KEY) || null; } catch (e) { return null; }
  }
  function setLocaleToLS(locale) {
    try { localStorage.setItem(LS_KEY, locale); } catch (e) {}
  }

  function normLocale(l) {
    if (!l) return null;
    const parts = l.replace('_','-').split('-');
    if (parts.length === 1) return parts[0].toLowerCase();
    return parts[0].toLowerCase() + "-" + parts[1].toUpperCase();
  }

  function resolveLocaleByCountry(countryCode) {
    if (!countryCode) return null;
    const cc = countryCode.toUpperCase();
    return COUNTRY_TO_LOCALE[cc] || null;
  }

  function resolveNavigatorLocale() {
    const cand = normLocale(navigator.language) || normLocale((navigator.languages||[])[0]);
    if (!cand) return null;
    if (DICT[cand]) return cand;
    const base = cand.split('-')[0];
    const hit = Object.keys(DICT).find(k => k.toLowerCase().startsWith(base.toLowerCase()+"-"));
    return hit || null;
  }

  function t(key, locale) {
    const loc = locale || currentLocale();
    const dict = DICT[loc] || DICT[DEFAULT_LOCALE];
    const path = key.split('.');
    let cur = dict;
    for (const p of path) {
      if (cur && typeof cur === 'object' && p in cur) cur = cur[p]; else return key;
    }
    return (typeof cur === 'string') ? cur : key;
  }

  function setHtmlLang(locale) {
    const html = document.documentElement;
    if (html) html.setAttribute("lang", (locale||DEFAULT_LOCALE).split('-')[0]);
    const titleEl = document.querySelector("title[data-i18n]");
    if (titleEl) titleEl.textContent = t("meta.title", locale);
  }

  function applyI18N(root = document) {
    const locale = currentLocale();
    root.querySelectorAll("[data-i18n]").forEach(el => {
      const key = el.getAttribute("data-i18n");
      if (key) el.textContent = t(key, locale);
    });
    // atributos: data-i18n-attr="placeholder:form.email.placeholder|aria-label:actions.toggleTheme"
    root.querySelectorAll("[data-i18n-attr]").forEach(el => {
      const spec = el.getAttribute("data-i18n-attr");
      if (!spec) return;
      spec.split("|").forEach(pair => {
        const [attr, k] = pair.split(":");
        if (attr && k) el.setAttribute(attr.trim(), t(k.trim(), locale));
      });
    });
    setHtmlLang(locale);
  }

  function currentLocale() {
    return _state.locale || DEFAULT_LOCALE;
  }

  const _state = { locale: null };

  function setLocale(locale) {
    const loc = normLocale(locale) || DEFAULT_LOCALE;
    _state.locale = DICT[loc] ? loc : DEFAULT_LOCALE;
    setLocaleToLS(_state.locale);
    applyI18N();
  }

  function setLocaleByCountry(countryCode) {
    const loc = resolveLocaleByCountry(countryCode) || DEFAULT_LOCALE;
    setLocale(loc);
  }

  function autoInit() {
    // prioridade: localStorage > país (select#pais ou window.__COUNTRY) > navegador > default
    const fromLS = getLocaleFromLS();
    let loc = fromLS && DICT[normLocale(fromLS)] ? normLocale(fromLS) : null;

    if (!loc) {
      const cc =
        (window.__COUNTRY || "") ||
        ((document.getElementById("pais")||{}).value || "");
      const byCC = resolveLocaleByCountry(cc);
      if (byCC && DICT[byCC]) loc = byCC;
    }

    if (!loc) {
      const nav = resolveNavigatorLocale();
      if (nav) loc = nav;
    }

    if (!loc) loc = DEFAULT_LOCALE;

    _state.locale = loc;
    setLocaleToLS(loc);
    applyI18N();
  }

  // exposição global
  window.I18N = {
    dict: DICT,
    t,                       // <--- EXPÕE A FUNÇÃO t()
    setLocale,
    setLocaleByCountry,
    currentLocale,
    apply: applyI18N,
    autoInit
  };
})();
