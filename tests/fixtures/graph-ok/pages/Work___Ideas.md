## Open tasks
	- {{query (and (task TODO DOING) [[Website Redesign]])}}
	- #+BEGIN_QUERY
	  {:title "Due this week"
	   :query [:find (pull ?b [*])
	           :in $ ?start ?end
	           :where
	           (task ?b #{"TODO" "DOING"}) ; both markers
	           (between ?b ?start ?end)]
	   :inputs [:today :+7d]}
	  #+END_QUERY
