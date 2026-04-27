%global upstream_name guest-oslogin

Name:           google-compute-engine-oslogin
Version:        20260129.00
Release:        3%{?dist}
Summary:        OS Login NSS/PAM modules and helpers for cloud SSH access
Summary(ru):    Модули NSS/PAM и утилиты OS Login для облачного SSH-доступа

License:        Apache-2.0
URL:            https://github.com/GoogleCloudPlatform/guest-oslogin
Source0:        %{url}/archive/refs/tags/%{version}.tar.gz

Packager:       NICE SOFT GROUP LLC (ООО "НАЙС СОФТ ГРУПП") 5024245440 <niceos@ncsgp.ru>
Vendor:         NiceSOFT
Distribution:   NiceOS.Core
BugURL:         https://bugs.niceos.ru/
VCS:            https://specs.niceos.ru/rmps/%{name}

BuildRequires:  gcc
BuildRequires:  gcc-c++
BuildRequires:  make
BuildRequires:  pkgconfig
BuildRequires:  pkgconfig(libcurl)
BuildRequires:  pkgconfig(json-c)
BuildRequires:  pam-devel
BuildRequires:  systemd-rpm-macros
BuildRequires:  authselect

Requires:       openssh-server
Requires:       pam
Requires:       shadow-utils
Requires:       sudo
Requires:       systemd

Requires(post):   systemd
Requires(preun):  systemd
Requires(postun): systemd

%{!?_pam_moduledir:%global _pam_moduledir %{_libdir}/security}
%{!?_authselect_dir:%global _authselect_dir %{_datadir}/authselect}

%description
OS Login runtime: NSS modules (oslogin/cache_oslogin), PAM modules,
helper tools for sshd AuthorizedKeysCommand/AuthorizedPrincipalsCommand,
and systemd timer to refresh OS Login cache.

This package is intentionally nscd-free: cache_oslogin + google-oslogin-cache.timer is used.

%description -l ru
Runtime OS Login: NSS-модули (oslogin/cache_oslogin), PAM-модули,
утилиты для AuthorizedKeysCommand/AuthorizedPrincipalsCommand в sshd,
и systemd-таймер для обновления OS Login кэша.

Пакет принципиально без nscd: используется cache_oslogin + google-oslogin-cache.timer.

%package        configs
Summary:        NiceOS integration assets for OS Login (drop-ins and vendor authselect profile)
Summary(ru):    Интеграционные файлы НАЙС.ОС для OS Login (drop-in’ы и vendor authselect profile)
Requires:       %{name}%{?_isa} = %{version}-%{release}
Requires:       openssh-server
Requires:       authselect

# Важно: configs НЕ применяет изменения автоматически и НЕ правит чужие файлы.
# Он только ставит "наши" файлы: sshd drop-in + vendor authselect profile + примеры.
%description    configs
Non-invasive NiceOS integration assets:
- sshd_config.d drop-ins owned by this package (OS Login commands + optional CA algorithms)
- vendor authselect profile (not selected automatically)
- example PAM snippet (manual include; package does not modify /etc/pam.d/*)

%description -l ru configs
Неинвазивные интеграционные файлы НАЙС.ОС:
- drop-in’ы sshd_config.d, принадлежащие этому пакету (команды OS Login + опциональные CA-algo)
- vendor authselect profile (НЕ выбирается автоматически)
- пример PAM-фрагмента (вручную; пакет НЕ правит /etc/pam.d/*)

%prep
%autosetup -n %{upstream_name}-%{version}

%build
%make_build %{?_smp_mflags}

%install
%make_install \
  DESTDIR=%{buildroot} \
  PREFIX=%{_prefix} \
  LIBDIR=%{_libdir} \
  PAMDIR=%{_pam_moduledir} \
  SYSTEMDUNITDIR=%{_unitdir} \
  PRESETDIR=%{_presetdir}

# ---- Fixup 1: move systemd units from /lib/systemd/system to %{_unitdir} ----
if [ -d %{buildroot}/lib/systemd/system ]; then
  install -d %{buildroot}%{_unitdir}
  for f in google-oslogin-cache.service google-oslogin-cache.timer; do
    if [ -f %{buildroot}/lib/systemd/system/$f ]; then
      mv -f %{buildroot}/lib/systemd/system/$f %{buildroot}%{_unitdir}/
    fi
  done
  rmdir --ignore-fail-on-non-empty -p %{buildroot}/lib/systemd/system 2>/dev/null || :
fi

# ---- Fixup 2: normalize weird NSS module names like libnss_oslogin-.so ----
if [ -f %{buildroot}%{_libdir}/libnss_oslogin-.so ]; then
  mv -f %{buildroot}%{_libdir}/libnss_oslogin-.so %{buildroot}%{_libdir}/libnss_oslogin-%{version}.so
  ln -sf libnss_oslogin-%{version}.so %{buildroot}%{_libdir}/libnss_oslogin.so.2
fi
if [ -f %{buildroot}%{_libdir}/libnss_cache_oslogin-.so ]; then
  mv -f %{buildroot}%{_libdir}/libnss_cache_oslogin-.so %{buildroot}%{_libdir}/libnss_cache_oslogin-%{version}.so
  ln -sf libnss_cache_oslogin-%{version}.so %{buildroot}%{_libdir}/libnss_cache_oslogin.so.2
fi

# ---- NiceOS required runtime dirs: sudoers + cache files (tmpfiles) ----
install -d %{buildroot}%{_tmpfilesdir}
cat > %{buildroot}%{_tmpfilesdir}/google-compute-engine-oslogin.conf <<'EOF'
d /var/google-sudoers.d 0750 root root -
d /var/google-users.d 0750 root root -
f /etc/oslogin_passwd.cache 0644 root root -
f /etc/oslogin_group.cache  0644 root root -
EOF
chmod 0644 %{buildroot}%{_tmpfilesdir}/google-compute-engine-oslogin.conf

install -d %{buildroot}%{_sysconfdir}/sudoers.d
cat > %{buildroot}%{_sysconfdir}/sudoers.d/google-oslogin <<'EOF'
# Managed by google-compute-engine-oslogin (NiceOS)
#includedir /var/google-sudoers.d
EOF
chmod 0440 %{buildroot}%{_sysconfdir}/sudoers.d/google-oslogin

# ---------------- configs subpackage (ONLY our files; no edits) ----------------

# 1) sshd drop-in enabling OS Login commands.
# NB: use an EARLY filename (05-...) to win against system-provided userdbctl config.
install -Dpm0644 /dev/null %{buildroot}%{_sysconfdir}/ssh/sshd_config.d/05-google-oslogin.conf
cat > %{buildroot}%{_sysconfdir}/ssh/sshd_config.d/05-google-oslogin.conf <<'EOF'
# Managed by google-compute-engine-oslogin-configs (NiceOS)
# Enables OS Login key/principal lookup.
AuthorizedKeysCommand /usr/bin/google_authorized_keys
AuthorizedKeysCommandUser root

AuthorizedPrincipalsCommand /usr/bin/google_authorized_principals %u %k
AuthorizedPrincipalsCommandUser root

EOF
chmod 0644 %{buildroot}%{_sysconfdir}/ssh/sshd_config.d/05-google-oslogin.conf

# 2) Optional CA signature algorithms drop-in (Yandex Cloud requirement in some setups).
install -Dpm0444 /dev/null %{buildroot}%{_sysconfdir}/ssh/sshd_config.d/20-sshd_casignature_alhgorithms.conf
cat > %{buildroot}%{_sysconfdir}/ssh/sshd_config.d/20-sshd_casignature_alhgorithms.conf <<'EOF'
# Managed by google-compute-engine-oslogin-configs (NiceOS)
# Some OS Login flows may require ssh-rsa CA signatures.
CASignatureAlgorithms +ssh-rsa
EOF

# 3) Vendor authselect profile: derived from default "local" but with oslogin NSS entries.
# This does NOT modify /etc/* by itself. Admin must select it explicitly.
BASE="%{_authselect_dir}/default/local"
if [ ! -d "$BASE" ]; then
  echo "ERROR: authselect base profile not found at $BASE" >&2
  exit 1
fi

VENDOR="%{buildroot}%{_authselect_dir}/vendor/niceos-oslogin"
install -d "$VENDOR"
cp -a "$BASE/"* "$VENDOR/"

# Patch nsswitch.conf inside vendor profile (our copy).
NSW="$VENDOR/nsswitch.conf"
sed -i -E 's/^passwd:.*/passwd:     files systemd cache_oslogin oslogin/' "$NSW"
sed -i -E 's/^group:.*/group:      files [SUCCESS=merge] systemd cache_oslogin oslogin/' "$NSW"

# Add a short README into the profile dir (owned by this package).
cat > "$VENDOR/README.niceos-oslogin" <<'EOF'
NiceOS OS Login vendor authselect profile.

This profile ONLY changes NSS order for passwd/group to include:
  cache_oslogin oslogin

To activate:
  authselect select niceos-oslogin --force
  authselect apply-changes
EOF
chmod 0644 "$VENDOR/README.niceos-oslogin"

# 4) Example PAM snippet (manual; package does not modify /etc/pam.d/*).
install -Dpm0644 /dev/null %{buildroot}%{_datadir}/google-oslogin/examples/pam/sshd.oslogin
cat > %{buildroot}%{_datadir}/google-oslogin/examples/pam/sshd.oslogin <<'EOF'
# Example snippet for /etc/pam.d/sshd (NiceOS style).
# Insert BEFORE: account include system-account
#
# account         requisite       pam_oslogin_login.so
# account         optional        pam_oslogin_admin.so
EOF
chmod 0644 %{buildroot}%{_datadir}/google-oslogin/examples/pam/sshd.oslogin

# 5) Docs: how to enable without touching чужие файлы автоматически.
install -Dpm0644 /dev/null %{buildroot}%{_docdir}/%{name}/README.NiceOS
cat > %{buildroot}%{_docdir}/%{name}/README.NiceOS <<'EOF'
NiceOS OS Login integration (non-invasive):

1) SSHD drop-ins are installed into:
   /etc/ssh/sshd_config.d/05-google-oslogin.conf
   /etc/ssh/sshd_config.d/20-sshd_casignature_alhgorithms.conf

   IMPORTANT: sshd must have:
     Include /etc/ssh/sshd_config.d/*.conf
   If your /etc/ssh/sshd_config does not include it, add it manually (outside RPM).

2) NSS via authselect (no automatic switching):
   This package provides vendor profile:
     /usr/share/authselect/vendor/niceos-oslogin/

   To activate:
     authselect select vendor/niceos-oslogin --force
     authselect apply-changes

3) PAM (manual only):
   PAM has no standard drop-in mechanism for /etc/pam.d/sshd.
   We provide an example snippet:
     /usr/share/google-oslogin/examples/pam/sshd.oslogin
   Add those lines manually to /etc/pam.d/sshd before 'account include system-account'.

4) Cache refresh timer:
   Enable as desired:
     systemctl enable --now google-oslogin-cache.timer

Yandex Cloud:
- Enable instance metadata: enable-oslogin=true
EOF
chmod 0644 %{buildroot}%{_docdir}/%{name}/README.NiceOS


install -Dpm0644 /dev/null %{buildroot}%{_sysconfdir}/pam.d/sshd-google-oslogin
cat > %{buildroot}%{_sysconfdir}/pam.d/sshd-google-oslogin <<'EOF'
# /etc/pam.d/sshd-google-oslogin  (owned by our package)
auth            include         system-auth

account         [success=ok default=ignore] pam_oslogin_login.so
account         optional        pam_oslogin_admin.so
account         include         system-account

password        include         system-password

session         include         system-session
session         optional        pam_mkhomedir.so umask=0077
EOF
chmod 0644 %{buildroot}%{_sysconfdir}/pam.d/sshd-google-oslogin

%post
/sbin/ldconfig || :
if command -v systemd-tmpfiles >/dev/null 2>&1; then
  systemd-tmpfiles --create %{_tmpfilesdir}/google-compute-engine-oslogin.conf >/dev/null 2>&1 || :
fi
%systemd_post google-oslogin-cache.service
%systemd_post google-oslogin-cache.timer

%preun
%systemd_preun google-oslogin-cache.service
%systemd_preun google-oslogin-cache.timer

%postun
%systemd_postun google-oslogin-cache.service
%systemd_postun google-oslogin-cache.timer
/sbin/ldconfig || :

%files
%license LICENSE
%doc README.md
%{_bindir}/google_oslogin_nss_cache
%{_bindir}/google_authorized_keys
%{_bindir}/google_authorized_keys_sk
%{_bindir}/google_authorized_principals

%{_libdir}/libnss_oslogin.so.2
%{_libdir}/libnss_oslogin-*.so
%{_libdir}/libnss_cache_oslogin.so.2
%{_libdir}/libnss_cache_oslogin-*.so

%{_pam_moduledir}/pam_oslogin_login.so
%{_pam_moduledir}/pam_oslogin_admin.so

%{_unitdir}/google-oslogin-cache.service
%{_unitdir}/google-oslogin-cache.timer
%{_presetdir}/90-google-compute-engine-oslogin.preset

%{_tmpfilesdir}/google-compute-engine-oslogin.conf
%config(noreplace) %{_sysconfdir}/sudoers.d/google-oslogin

%{_mandir}/man8/nss-oslogin.8*
%{_mandir}/man8/nss-cache-oslogin.8*
%{_mandir}/man8/libnss_oslogin.so.2.8*
%{_mandir}/man8/libnss_cache_oslogin.so.2.8*

%{_sysconfdir}/pam.d/sshd-google-oslogin

%files configs
%doc %{_docdir}/%{name}/README.NiceOS

%config(noreplace) %{_sysconfdir}/ssh/sshd_config.d/05-google-oslogin.conf
%config(noreplace) %{_sysconfdir}/ssh/sshd_config.d/20-sshd_casignature_alhgorithms.conf

%{_authselect_dir}/vendor/niceos-oslogin/
%{_datadir}/google-oslogin/examples/pam/sshd.oslogin

%changelog
* Thu Feb 12 2026 NiceOS Team <niceos@ncsgp.ru> - 20260129.00-3
- Non-invasive NiceOS integration: only drop-ins + vendor authselect profile + examples
- No automatic edits of sshd_config, pam.d, or active authselect selection
- Keep timer/cache runtime and normalized NSS module names
