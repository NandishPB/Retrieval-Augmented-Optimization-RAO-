
CREATE TABLE char_name (
    id integer NOT NULL PRIMARY KEY,
    name text NOT NULL,
    imdb_index character varying(12),
    imdb_id integer,
    name_pcode_nf character varying(5),
    surname_pcode character varying(5),
    md5sum character varying(32)
);


CREATE TABLE comp_cast_type (
    id integer NOT NULL PRIMARY KEY,
    kind character varying(32) NOT NULL
);


CREATE TABLE company_name (
    id integer NOT NULL PRIMARY KEY,
    name text NOT NULL,
    country_code character varying(255),
    imdb_id integer,
    name_pcode_nf character varying(5),
    name_pcode_sf character varying(5),
    md5sum character varying(32)
);


CREATE TABLE company_type (
    id integer NOT NULL PRIMARY KEY,
    kind character varying(32) NOT NULL
);


CREATE TABLE info_type (
    id integer NOT NULL PRIMARY KEY,
    info character varying(32) NOT NULL
);

CREATE TABLE keyword (
    id integer NOT NULL PRIMARY KEY,
    keyword text NOT NULL,
    phonetic_code character varying(5)
);


CREATE TABLE kind_type (
    id integer NOT NULL PRIMARY KEY,
    kind character varying(15) NOT NULL
);


CREATE TABLE link_type (
    id integer NOT NULL PRIMARY KEY,
    link character varying(32) NOT NULL
);


CREATE TABLE name (
    id integer NOT NULL PRIMARY KEY,
    name text NOT NULL,
    imdb_index character varying(12),
    imdb_id integer,
    gender character varying(1),
    name_pcode_cf character varying(5),
    name_pcode_nf character varying(5),
    surname_pcode character varying(5),
    md5sum character varying(32)
);


CREATE TABLE role_type (
    id integer NOT NULL PRIMARY KEY,
    role character varying(32) NOT NULL
);


CREATE TABLE title (
    id integer NOT NULL PRIMARY KEY,
    title text NOT NULL,
    imdb_index character varying(12),
    kind_id integer NOT NULL,
    production_year integer,
    imdb_id integer,
    phonetic_code character varying(5),
    episode_of_id integer,
    season_nr integer,
    episode_nr integer,
    series_years character varying(49),
    md5sum character varying(32),

    CONSTRAINT fk_t_kind_id FOREIGN KEY (kind_id) REFERENCES kind_type(id) ON DELETE CASCADE
);

CREATE INDEX t_kind_id ON title(kind_id);


CREATE TABLE aka_name (
    id integer NOT NULL PRIMARY KEY,
    person_id integer NOT NULL,
    name text NOT NULL,
    imdb_index character varying(12),
    name_pcode_cf character varying(5),
    name_pcode_nf character varying(5),
    surname_pcode character varying(5),
    md5sum character varying(32),

    CONSTRAINT fk_an_person_id FOREIGN KEY (person_id) REFERENCES name(id) ON DELETE CASCADE
);

CREATE INDEX an_person_id ON aka_name(person_id);


CREATE TABLE aka_title (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer NOT NULL,
    title text NOT NULL,
    imdb_index character varying(12),
    kind_id integer NOT NULL,
    production_year integer,
    phonetic_code character varying(5),
    episode_of_id integer,
    season_nr integer,
    episode_nr integer,
    note text,
    md5sum character varying(32),

    CONSTRAINT fk_at_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE
);

CREATE INDEX at_movie_id ON aka_title(movie_id);


CREATE TABLE cast_info (
    id integer NOT NULL PRIMARY KEY,
    person_id integer NOT NULL,
    movie_id integer NOT NULL,
    person_role_id integer,
    note text,
    nr_order integer,
    role_id integer NOT NULL,

    CONSTRAINT fk_ci_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_ci_person_id FOREIGN KEY (person_id) REFERENCES name(id) ON DELETE CASCADE,
    CONSTRAINT fk_ci_person_role_id FOREIGN KEY (person_role_id) REFERENCES char_name(id) ON DELETE CASCADE,
    CONSTRAINT fk_ci_role_id FOREIGN KEY (role_id) REFERENCES role_type(id) ON DELETE CASCADE
);

CREATE INDEX ci_movie_id ON cast_info(movie_id);
CREATE INDEX ci_person_id ON cast_info(person_id);
CREATE INDEX ci_person_role_id ON cast_info(person_role_id);
CREATE INDEX ci_role_id ON cast_info(role_id);


CREATE TABLE complete_cast (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer,
    subject_id integer NOT NULL,
    status_id integer NOT NULL,

    CONSTRAINT fk_cc_subject_id FOREIGN KEY (subject_id) REFERENCES comp_cast_type(id) ON DELETE CASCADE,
    CONSTRAINT fk_cc_status_id FOREIGN KEY (status_id) REFERENCES comp_cast_type(id) ON DELETE CASCADE,
    CONSTRAINT fk_cc_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE
);

CREATE INDEX cc_subject_id ON complete_cast(subject_id);
CREATE INDEX cc_status_id ON complete_cast(status_id);
CREATE INDEX cc_movie_id ON complete_cast(movie_id);


CREATE TABLE movie_companies (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer NOT NULL,
    company_id integer NOT NULL,
    company_type_id integer NOT NULL,
    note text,

    CONSTRAINT fk_mc_company_id FOREIGN KEY (company_id) REFERENCES company_name(id) ON DELETE CASCADE,
    CONSTRAINT fk_mc_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_mc_company_type_id FOREIGN KEY (company_type_id) REFERENCES company_type(id) ON DELETE CASCADE
);

CREATE INDEX mc_company_id ON movie_companies(company_id);
CREATE INDEX mc_movie_id ON movie_companies(movie_id);
CREATE INDEX mc_company_type_id ON movie_companies(company_type_id);


CREATE TABLE movie_info (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer NOT NULL,
    info_type_id integer NOT NULL,
    info text NOT NULL,
    note text,

    CONSTRAINT fk_mi_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_mi_info_type_id FOREIGN KEY (info_type_id) REFERENCES info_type(id) ON DELETE CASCADE
);

CREATE INDEX mi_movie_id ON movie_info(movie_id);
CREATE INDEX mi_info_type_id ON movie_info(info_type_id);


CREATE TABLE movie_info_idx (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer NOT NULL,
    info_type_id integer NOT NULL,
    info text NOT NULL,
    note text,

    CONSTRAINT fk_mi_idx_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_mi_idx_info_type_id FOREIGN KEY (info_type_id) REFERENCES info_type(id) ON DELETE CASCADE
);

CREATE INDEX mi_idx_movie_id ON movie_info_idx(movie_id);
CREATE INDEX mi_idx_info_type_id ON movie_info_idx(info_type_id);


CREATE TABLE movie_keyword (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer NOT NULL,
    keyword_id integer NOT NULL,

    CONSTRAINT fk_mk_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_mk_keyword_id FOREIGN KEY (keyword_id) REFERENCES keyword(id) ON DELETE CASCADE
);

CREATE INDEX mk_movie_id ON movie_keyword(movie_id);
CREATE INDEX mk_keyword_id ON movie_keyword(keyword_id);


CREATE TABLE movie_link (
    id integer NOT NULL PRIMARY KEY,
    movie_id integer NOT NULL,
    linked_movie_id integer NOT NULL,
    link_type_id integer NOT NULL,

    CONSTRAINT fk_ml_movie_id FOREIGN KEY (movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_ml_linked_movie_id FOREIGN KEY (linked_movie_id) REFERENCES title(id) ON DELETE CASCADE,
    CONSTRAINT fk_ml_link_type_id FOREIGN KEY (link_type_id) REFERENCES link_type(id) ON DELETE CASCADE
);

CREATE INDEX ml_movie_id ON movie_link(movie_id);
CREATE INDEX ml_linked_movie_id ON movie_link(linked_movie_id);
CREATE INDEX ml_link_type_id ON movie_link(link_type_id);


CREATE TABLE person_info (
    id integer NOT NULL PRIMARY KEY,
    person_id integer NOT NULL,
    info_type_id integer NOT NULL,
    info text NOT NULL,
    note text,

    CONSTRAINT fk_pi_info_type_id FOREIGN KEY (info_type_id) REFERENCES info_type(id) ON DELETE CASCADE,
    CONSTRAINT fk_pi_person_id FOREIGN KEY (person_id) REFERENCES name(id) ON DELETE CASCADE
);

CREATE INDEX pi_info_type_id ON person_info(info_type_id);
CREATE INDEX pi_person_id ON person_info(person_id);
