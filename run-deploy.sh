docker build -t python-alpine:latest -f Dockerfile.Python .

docker tag python-alpine:latest thofa/distribution_repo:latest

docker push thofa/distribution_repo:latest

fly apps create 177396-python

fly secrets set APP_NAME="177396-python"  API_TOKEN="FlyV1 fm2_lJPECAAAAAAAFAA7xBCQHD15VIENCjk5CARf6nzdwrVodHRwczovL2FwaS5mbHkuaW8vdjGUAJLOABj8EB8Lk7lodHRwczovL2FwaS5mbHkuaW8vYWFhL3YxxDw+YNWb3Dfm7k2xEQTrCse+69cM7bAiKp5g66gCzuL+5joaE9kyzPkgnuIzMJL7GUddHkDwL5FXaJiHt+zETkIMkZSo562SwiJnoEDize+G1z22Usuax+p+awTnPgqeO/5lB3/vY4pslreAn80JFAgrQpNu8ptJIIIW6TXMz4O26ZqDP1Ge9oh9yDS728QgmWwWGvCDvLxmjJEPy/zFyHFO2S+0TMtDBm1f/KgCQ74=,fm2_lJPETkIMkZSo562SwiJnoEDize+G1z22Usuax+p+awTnPgqeO/5lB3/vY4pslreAn80JFAgrQpNu8ptJIIIW6TXMz4O26ZqDP1Ge9oh9yDS728QQUV2viZSAhBC0DR83BZL8OcO5aHR0cHM6Ly9hcGkuZmx5LmlvL2FhYS92MZgEks5p++3izm2+VQAXzgAX8DwKkc4AF/A8DMQQTuOhOBcYpaIcxaf0N9bjf8QgINrW7Gqh6Km0GYSLlkCJTo0ZchYL65tTvGr4/vm92Kw=" --app 177396-python

fly deploy

fly scale count 1 --app 177396-python

watch -n 10 "wget -qO- https://177396-python.fly.dev/"




