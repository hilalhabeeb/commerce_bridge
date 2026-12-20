set -euo pipefail
echo /home/frappe/frappe-bench/apps/commerce_bridge > "$(env/bin/python -c 'import site; print(site.getsitepackages()[0])')/commerce_bridge.pth"
cp apps/commerce_bridge/tests/sandbox/scenario.py apps/commerce_bridge/commerce_bridge/sandbox_test.py
ls -1 apps > sites/apps.txt
bench set-config -g db_host db
bench set-config -g redis_cache redis://cache:6379/0
bench set-config -g redis_queue redis://cache:6379/1
bench set-config -g redis_socketio redis://cache:6379/2
bench new-site test.localhost --db-root-password disposable --admin-password disposable --mariadb-user-host-login-scope=% --install-app erpnext
bench --site test.localhost install-app commerce_bridge
bench --site test.localhost execute commerce_bridge.sandbox_test.run
bench --site test.localhost set-admin-password disposable
