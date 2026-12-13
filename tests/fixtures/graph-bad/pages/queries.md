- {{query (and [[a]] (task TODO)}}
- #+BEGIN_QUERY
  {:query [:find (pull ?b [*])
           :where [?b :block/marker "TODO"}
  #+END_QUERY
- #+BEGIN_QUERY
  {:query [:find (pull ?b [*]) :in $ ?a ?b :where (between ?b ?a ?b)]
   :inputs [:today]}
  #+END_QUERY
- ```
  open
