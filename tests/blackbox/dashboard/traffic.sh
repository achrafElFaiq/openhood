# sends the same known requests to $1 (a base address); prints "status path" then the answer
go(){ curl -s -w '\n%{http_code} %{url_effective}\n' "$@" | sed "s#$B##"; }
B=$1
go $B/orders/4; go $B/orders/5?verbose=true; go $B/orders/abc
go -X POST $B/orders -H 'content-type: application/json' -d '{"customer":"Ana","items":[{"sku":"A-1","qty":2},{"sku":"B-2","qty":1}]}'
go -X POST $B/orders -H 'content-type: application/json' -d '{"customer":"Ana","items":[]}'
go "$B/variant?mode=cheap&x=1"; go "$B/variant?mode=costly&x=1"
go $B/fact/5; go "$B/slow?ms=50"; go "$B/stream?n=3"; go "$B/weird?text=hello"
go $B/crash; go $B/handled; go $B/missing; go $B/page; go $B/secret -H 'x-api-key: made-up-key-1'
go -X DELETE $B/orders/3; go -F file=@$0 -F title=doc $B/upload
